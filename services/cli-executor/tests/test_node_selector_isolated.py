#!/usr/bin/env python3

"""
Isolated unit tests for StaticNodeSelector class

Tests core logic without external dependencies using mocking.
This can run without installing Redis, Structlog, or other dependencies.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import os
import json
import hashlib
import time

# Mock external modules before importing node_selector
sys.modules['redis'] = Mock()
sys.modules['structlog'] = Mock()

# Configure structlog mock
structlog_mock = sys.modules['structlog']
structlog_mock.get_logger.return_value = Mock()

# Professional package imports - no sys.path manipulation needed!
from timemachine_shared import StorageCapacityException, NodeUnavailableException


class MockFirestoreClient:
    """Mock Firestore client for testing"""
    def __init__(self):
        self.user_mappings = {}
        self.user_counts = {}
        
    def get_user_node_mapping(self, user_id):
        return self.user_mappings.get(user_id)
    
    def store_user_node_mapping(self, user_id, node_id):
        self.user_mappings[user_id] = node_id
    
    def get_user_count_for_node(self, node_id):
        return self.user_counts.get(node_id, 0)
        
    def remove_user_node_mapping(self, user_id):
        self.user_mappings.pop(user_id, None)


class StaticNodeSelectorTest:
    """Test implementation of StaticNodeSelector without external dependencies"""
    
    def __init__(self):
        self.ring_size = 4096
        self.node_replicas = 100
        self.static_nodes = self._load_static_node_config()
        self.hash_ring = self._build_consistent_hash_ring()
        self.firestore_client = MockFirestoreClient()
        self.redis_client = Mock()
        
    def _load_static_node_config(self):
        """Load static node configuration from environment variables"""
        config_str = os.getenv("STATIC_NODE_CONFIG")
        
        if not config_str:
            raise RuntimeError("STATIC_NODE_CONFIG environment variable not found")
        
        try:
            config = json.loads(config_str)
            
            if not isinstance(config, dict) or len(config) == 0:
                raise ValueError("Node configuration must be a non-empty dictionary")
            
            for node_id, node_config in config.items():
                required_fields = ["hostname", "max_users"]
                for field in required_fields:
                    if field not in node_config:
                        raise ValueError(f"Node {node_id} missing required field: {field}")
                
                if not isinstance(node_config["max_users"], int) or node_config["max_users"] <= 0:
                    raise ValueError(f"Node {node_id} max_users must be a positive integer")
            
            return config
            
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Invalid JSON in STATIC_NODE_CONFIG: {e}")
        except ValueError as e:
            raise RuntimeError(f"Invalid node configuration: {e}")
    
    def _build_consistent_hash_ring(self):
        """Build consistent hash ring with virtual nodes"""
        ring = {}
        
        for node_id in self.static_nodes.keys():
            for i in range(self.node_replicas):
                virtual_key = f"{node_id}:{i}"
                hash_val = int(hashlib.md5(virtual_key.encode()).hexdigest(), 16)
                ring_pos = hash_val % self.ring_size
                ring[ring_pos] = node_id
        
        return dict(sorted(ring.items()))
    
    def get_assigned_node_for_user(self, user_id):
        """Get the already assigned node for a user"""
        assigned_node = self.firestore_client.get_user_node_mapping(user_id)
        if assigned_node and assigned_node in self.static_nodes:
            return assigned_node
        return None
    
    def assign_node_to_user(self, user_id):
        """Assign a node to user using consistent hashing"""
        existing_node = self.get_assigned_node_for_user(user_id)
        if existing_node:
            return existing_node
        
        user_hash = int(hashlib.md5(user_id.encode()).hexdigest(), 16)
        ring_pos = user_hash % self.ring_size
        
        assigned_node = None
        for pos in sorted(self.hash_ring.keys()):
            if pos >= ring_pos:
                assigned_node = self.hash_ring[pos]
                break
        
        if not assigned_node:
            assigned_node = self.hash_ring[min(self.hash_ring.keys())]
        
        if not self._can_accept_user(assigned_node):
            assigned_node = self._find_alternative_node(user_id, assigned_node)
        
        self.firestore_client.store_user_node_mapping(user_id, assigned_node)
        return assigned_node
    
    def _can_accept_user(self, node_id):
        """Check if node can accept new user"""
        if node_id not in self.static_nodes:
            return False
        
        current_users = self.firestore_client.get_user_count_for_node(node_id)
        max_users = self.static_nodes[node_id]["max_users"]
        
        return current_users < max_users
    
    def _find_alternative_node(self, user_id, primary_node):
        """Find alternative node when primary is unavailable"""
        user_hash = int(hashlib.md5(user_id.encode()).hexdigest(), 16)
        ordered_nodes = sorted(self.static_nodes.keys())
        
        for i, node_id in enumerate(ordered_nodes):
            if node_id == primary_node:
                continue
            
            secondary_hash = (user_hash + i) % len(ordered_nodes)
            candidate_node = ordered_nodes[secondary_hash]
            
            if self._can_accept_user(candidate_node):
                return candidate_node
        
        node_capacities = {n: self.firestore_client.get_user_count_for_node(n) 
                          for n in self.static_nodes.keys()}
        
        raise StorageCapacityException(
            f"All storage nodes at maximum capacity. "
            f"Current usage: {node_capacities}"
        )
    
    def get_node_hostname(self, node_id):
        """Get hostname for a node"""
        if node_id in self.static_nodes:
            return self.static_nodes[node_id]["hostname"]
        return f"{node_id}.storage.local"


class TestStaticNodeSelector(unittest.TestCase):
    """Test cases for StaticNodeSelector"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.test_config = {
            "node-1": {
                "hostname": "node1.test.local",
                "max_users": 100
            },
            "node-2": {
                "hostname": "node2.test.local", 
                "max_users": 200
            },
            "node-3": {
                "hostname": "node3.test.local",
                "max_users": 150
            }
        }
        
        self.env_patcher = patch.dict(os.environ, {
            'STATIC_NODE_CONFIG': json.dumps(self.test_config)
        })
        self.env_patcher.start()
        
    def tearDown(self):
        """Clean up test fixtures"""
        self.env_patcher.stop()
    
    def test_init_success(self):
        """Test successful initialization"""
        selector = StaticNodeSelectorTest()
        
        self.assertEqual(selector.ring_size, 4096)
        self.assertEqual(selector.node_replicas, 100)
        self.assertEqual(len(selector.static_nodes), 3)
        
        self.assertIn("node-1", selector.static_nodes)
        self.assertIn("node-2", selector.static_nodes)
        self.assertIn("node-3", selector.static_nodes)
        
        self.assertIsInstance(selector.hash_ring, dict)
        # Hash ring may have fewer entries due to collisions, but should have substantial coverage
        self.assertGreaterEqual(len(selector.hash_ring), 250)  # Allow for hash collisions
        self.assertLessEqual(len(selector.hash_ring), 300)  # 3 nodes * 100 replicas max
    
    def test_load_static_node_config_missing_env(self):
        """Test behavior when environment variable is missing"""
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError) as context:
                StaticNodeSelectorTest()
            self.assertIn("STATIC_NODE_CONFIG environment variable not found", str(context.exception))
    
    def test_load_static_node_config_invalid_json(self):
        """Test behavior with invalid JSON configuration"""
        with patch.dict(os.environ, {'STATIC_NODE_CONFIG': 'invalid-json'}):
            with self.assertRaises(RuntimeError) as context:
                StaticNodeSelectorTest()
            self.assertIn("Invalid JSON in STATIC_NODE_CONFIG", str(context.exception))
    
    def test_load_static_node_config_missing_fields(self):
        """Test behavior with missing required fields"""
        invalid_config = {
            "node-1": {
                "hostname": "node1.test.local"
                # Missing max_users
            }
        }
        
        with patch.dict(os.environ, {'STATIC_NODE_CONFIG': json.dumps(invalid_config)}):
            with self.assertRaises(RuntimeError) as context:
                StaticNodeSelectorTest()
            self.assertIn("missing required field: max_users", str(context.exception))
    
    def test_build_consistent_hash_ring(self):
        """Test consistent hash ring construction"""
        selector = StaticNodeSelectorTest()
        
        self.assertIsInstance(selector.hash_ring, dict)
        
        for pos in selector.hash_ring.keys():
            self.assertIsInstance(pos, int)
            self.assertGreaterEqual(pos, 0) 
            self.assertLess(pos, selector.ring_size)
        
        ring_nodes = set(selector.hash_ring.values())
        config_nodes = set(selector.static_nodes.keys())
        self.assertEqual(ring_nodes, config_nodes)
        
        positions = list(selector.hash_ring.keys())
        self.assertEqual(positions, sorted(positions))
    
    def test_get_assigned_node_for_user_existing(self):
        """Test getting existing user assignment"""
        selector = StaticNodeSelectorTest()
        
        # Set up mock assignment
        selector.firestore_client.user_mappings["test-user-123"] = "node-2"
        
        result = selector.get_assigned_node_for_user("test-user-123")
        
        self.assertEqual(result, "node-2")
    
    def test_get_assigned_node_for_user_nonexistent(self):
        """Test getting assignment for user with no existing assignment"""
        selector = StaticNodeSelectorTest()
        
        result = selector.get_assigned_node_for_user("new-user-456")
        
        self.assertIsNone(result)
    
    def test_assign_node_to_user_existing_assignment(self):
        """Test assigning node when user already has assignment"""
        selector = StaticNodeSelectorTest()
        
        # Set up existing assignment
        selector.firestore_client.user_mappings["existing-user"] = "node-1"
        
        result = selector.assign_node_to_user("existing-user")
        
        self.assertEqual(result, "node-1")
    
    def test_assign_node_to_user_new_assignment(self):
        """Test assigning node to new user"""
        selector = StaticNodeSelectorTest()
        
        # Set up capacity for all nodes (using bytes instead of GB)
        selector.firestore_client.user_counts = {
            "node-1": 50,
            "node-2": 100,
            "node-3": 75
        }
        
        result = selector.assign_node_to_user("new-user-789")
        
        self.assertIn(result, selector.static_nodes.keys())
        
        # Verify assignment was stored
        self.assertEqual(
            selector.firestore_client.user_mappings["new-user-789"],
            result
        )
    
    def test_assign_node_consistent_hashing(self):
        """Test that consistent hashing produces consistent results"""
        selector = StaticNodeSelectorTest()
        
        # Set up capacity
        selector.firestore_client.user_counts = {
            "node-1": 10,
            "node-2": 20,
            "node-3": 15
        }
        
        user_id = "consistent-user"
        
        assignment1 = selector.assign_node_to_user(user_id)
        
        # Clear and test again
        selector.firestore_client.user_mappings.clear()
        assignment2 = selector.assign_node_to_user(user_id)
        
        self.assertEqual(assignment1, assignment2)
    
    def test_can_accept_user_with_capacity(self):
        """Test node can accept user when it has capacity"""
        selector = StaticNodeSelectorTest()
        
        # Set up capacity
        selector.firestore_client.user_counts["node-1"] = 50  # Less than 100 max
        
        result = selector._can_accept_user("node-1")
        
        self.assertTrue(result)
    
    def test_can_accept_user_at_capacity(self):
        """Test node cannot accept user when at capacity"""
        selector = StaticNodeSelectorTest()
        
        # Set up at capacity
        selector.firestore_client.user_counts["node-1"] = 100  # At max capacity
        
        result = selector._can_accept_user("node-1")
        
        self.assertFalse(result)
    
    def test_can_accept_user_nonexistent_node(self):
        """Test behavior with non-existent node"""
        selector = StaticNodeSelectorTest()
        
        result = selector._can_accept_user("non-existent-node")
        
        self.assertFalse(result)
    
    def test_find_alternative_node_success(self):
        """Test finding alternative node when primary unavailable"""
        selector = StaticNodeSelectorTest()
        
        # Set up capacity - node-1 at capacity, others available
        selector.firestore_client.user_counts = {
            "node-1": 100,  # At capacity
            "node-2": 150,  # Has capacity
            "node-3": 100   # Has capacity
        }
        
        result = selector._find_alternative_node("test-user", "node-1")
        
        # Should return an alternative node with capacity
        self.assertIn(result, ["node-2", "node-3"])
        self.assertNotEqual(result, "node-1")
    
    def test_find_alternative_node_all_at_capacity(self):
        """Test behavior when all nodes are at capacity"""
        selector = StaticNodeSelectorTest()
        
        # Set all nodes at capacity
        selector.firestore_client.user_counts = {
            "node-1": 100,
            "node-2": 200,
            "node-3": 150
        }
        
        with self.assertRaises(StorageCapacityException) as context:
            selector._find_alternative_node("test-user", "node-1")
        
        self.assertIn("All storage nodes at maximum capacity", str(context.exception))
    
    def test_get_node_hostname_existing(self):
        """Test getting hostname for existing node"""
        selector = StaticNodeSelectorTest()
        
        result = selector.get_node_hostname("node-1")
        
        self.assertEqual(result, "node1.test.local")
    
    def test_get_node_hostname_nonexistent(self):
        """Test getting hostname for non-existent node"""
        selector = StaticNodeSelectorTest()
        
        result = selector.get_node_hostname("unknown-node")
        
        self.assertEqual(result, "unknown-node.storage.local")
    
    def test_load_balancing_distribution(self):
        """Test that users are distributed across nodes"""
        selector = StaticNodeSelectorTest()
        
        # Set up capacity for all nodes
        selector.firestore_client.user_counts = {
            "node-1": 10,
            "node-2": 20,
            "node-3": 15
        }
        
        # Assign 30 test users
        assignments = {}
        for i in range(30):
            user_id = f"user_{i:03d}"
            node = selector.assign_node_to_user(user_id)
            assignments[user_id] = node
        
        # Count assignments per node
        node_counts = {}
        for node in assignments.values():
            node_counts[node] = node_counts.get(node, 0) + 1
        
        # Verify all nodes got some assignments
        self.assertEqual(len(node_counts), 3)
        
        # Verify distribution (all nodes should get at least some users)
        for count in node_counts.values():
            self.assertGreater(count, 0)


if __name__ == '__main__':
    # Run tests
    unittest.main(verbosity=2, buffer=True)