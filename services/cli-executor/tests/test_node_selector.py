#!/usr/bin/env python3

"""
Unit tests for StaticNodeSelector class

Tests the core functionality of consistent hashing, node assignment,
capacity management, and error handling without external dependencies.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import os
import json
import hashlib
import time

# Professional package imports - no sys.path manipulation needed!
from timemachine_shared import StaticNodeSelector
from timemachine_shared import StorageCapacityException, NodeUnavailableException


class TestStaticNodeSelector(unittest.TestCase):
    """Test cases for StaticNodeSelector"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Mock configuration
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
        
        # Mock environment variables
        self.env_patcher = patch.dict(os.environ, {
            'STATIC_NODE_CONFIG': json.dumps(self.test_config),
            'REDIS_URL': 'redis://localhost:6379/0'
        })
        self.env_patcher.start()
        
        # Mock Redis client
        self.redis_mock = Mock()
        self.redis_patcher = patch('node_selector.redis.Redis.from_url', return_value=self.redis_mock)
        self.redis_patcher.start()
        
        # Mock Firestore client
        self.firestore_mock = Mock()
        self.firestore_patcher = patch('node_selector.firestore_client', self.firestore_mock)
        self.firestore_patcher.start()
        
    def tearDown(self):
        """Clean up test fixtures"""
        self.env_patcher.stop()
        self.redis_patcher.stop()
        self.firestore_patcher.stop()
    
    def test_init_success(self):
        """Test successful initialization"""
        selector = StaticNodeSelector()
        
        # Verify basic attributes
        self.assertEqual(selector.ring_size, 4096)
        self.assertEqual(selector.node_replicas, 100)
        self.assertEqual(len(selector.static_nodes), 3)
        
        # Verify nodes loaded correctly
        self.assertIn("node-1", selector.static_nodes)
        self.assertIn("node-2", selector.static_nodes)
        self.assertIn("node-3", selector.static_nodes)
        
        # Verify hash ring built
        self.assertIsInstance(selector.hash_ring, dict)
        self.assertEqual(len(selector.hash_ring), 300)  # 3 nodes * 100 replicas
    
    def test_load_static_node_config_missing_env(self):
        """Test behavior when environment variable is missing"""
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError) as context:
                StaticNodeSelector()
            self.assertIn("STATIC_NODE_CONFIG environment variable not found", str(context.exception))
    
    def test_load_static_node_config_invalid_json(self):
        """Test behavior with invalid JSON configuration"""
        with patch.dict(os.environ, {'STATIC_NODE_CONFIG': 'invalid-json'}):
            with self.assertRaises(RuntimeError) as context:
                StaticNodeSelector()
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
                StaticNodeSelector()
            self.assertIn("missing required field: max_users", str(context.exception))
    
    def test_load_static_node_config_invalid_max_users(self):
        """Test behavior with invalid max_users values"""
        invalid_config = {
            "node-1": {
                "hostname": "node1.test.local",
                "max_users": -1  # Invalid value
            }
        }
        
        with patch.dict(os.environ, {'STATIC_NODE_CONFIG': json.dumps(invalid_config)}):
            with self.assertRaises(RuntimeError) as context:
                StaticNodeSelector()
            self.assertIn("max_users must be a positive integer", str(context.exception))
    
    def test_build_consistent_hash_ring(self):
        """Test consistent hash ring construction"""
        selector = StaticNodeSelector()
        
        # Verify ring structure
        self.assertIsInstance(selector.hash_ring, dict)
        
        # Verify all positions are integers
        for pos in selector.hash_ring.keys():
            self.assertIsInstance(pos, int)
            self.assertGreaterEqual(pos, 0) 
            self.assertLess(pos, selector.ring_size)
        
        # Verify all nodes are represented
        ring_nodes = set(selector.hash_ring.values())
        config_nodes = set(selector.static_nodes.keys())
        self.assertEqual(ring_nodes, config_nodes)
        
        # Verify ring is sorted
        positions = list(selector.hash_ring.keys())
        self.assertEqual(positions, sorted(positions))
    
    def test_get_assigned_node_for_user_existing(self):
        """Test getting existing user assignment"""
        selector = StaticNodeSelector()
        
        # Mock Firestore returning existing assignment
        self.firestore_mock.get_user_node_mapping.return_value = "node-2"
        
        result = selector.get_assigned_node_for_user("test-user-123")
        
        self.assertEqual(result, "node-2")
        self.firestore_mock.get_user_node_mapping.assert_called_once_with("test-user-123")
    
    def test_get_assigned_node_for_user_nonexistent(self):
        """Test getting assignment for user with no existing assignment"""
        selector = StaticNodeSelector()
        
        # Mock Firestore returning None
        self.firestore_mock.get_user_node_mapping.return_value = None
        
        result = selector.get_assigned_node_for_user("new-user-456")
        
        self.assertIsNone(result)
        self.firestore_mock.get_user_node_mapping.assert_called_once_with("new-user-456")
    
    def test_get_assigned_node_for_user_invalid_node(self):
        """Test behavior when user assigned to non-existent node"""
        selector = StaticNodeSelector()
        
        # Mock Firestore returning non-existent node
        self.firestore_mock.get_user_node_mapping.return_value = "invalid-node"
        
        result = selector.get_assigned_node_for_user("orphaned-user")
        
        self.assertIsNone(result)
    
    def test_assign_node_to_user_existing_assignment(self):
        """Test assigning node when user already has assignment"""
        selector = StaticNodeSelector()
        
        # Mock existing assignment
        self.firestore_mock.get_user_node_mapping.return_value = "node-1"
        
        result = selector.assign_node_to_user("existing-user")
        
        self.assertEqual(result, "node-1")
        # Should not try to store new assignment
        self.firestore_mock.store_user_node_mapping.assert_not_called()
    
    def test_assign_node_to_user_new_assignment(self):
        """Test assigning node to new user"""
        selector = StaticNodeSelector()
        
        # Mock no existing assignment
        self.firestore_mock.get_user_node_mapping.return_value = None
        
        # Mock node health and capacity checks
        selector._is_node_healthy = Mock(return_value=True)
        self.firestore_mock.get_user_count_for_node.return_value = 50
        
        result = selector.assign_node_to_user("new-user-789")
        
        # Should return one of the configured nodes
        self.assertIn(result, selector.static_nodes.keys())
        
        # Should store the assignment
        self.firestore_mock.store_user_node_mapping.assert_called_once_with("new-user-789", result)
    
    def test_assign_node_consistent_hashing(self):
        """Test that consistent hashing produces consistent results"""
        selector = StaticNodeSelector()
        
        # Mock no existing assignments
        self.firestore_mock.get_user_node_mapping.return_value = None
        
        # Mock node health and capacity checks
        selector._is_node_healthy = Mock(return_value=True)
        self.firestore_mock.get_user_count_for_node.return_value = 10
        
        # Same user should always get same node
        user_id = "consistent-user"
        
        assignment1 = selector.assign_node_to_user(user_id)
        # Reset mocks
        self.firestore_mock.reset_mock()
        self.firestore_mock.get_user_node_mapping.return_value = None
        
        assignment2 = selector.assign_node_to_user(user_id)
        
        self.assertEqual(assignment1, assignment2)
    
    def test_can_accept_user_healthy_with_capacity(self):
        """Test node can accept user when healthy and has capacity"""
        selector = StaticNodeSelector()
        
        # Mock healthy node with capacity
        selector._is_node_healthy = Mock(return_value=True)
        self.firestore_mock.get_user_count_for_node.return_value = 50  # Less than 100 max
        
        result = selector._can_accept_user("node-1")
        
        self.assertTrue(result)
    
    def test_can_accept_user_unhealthy(self):
        """Test node cannot accept user when unhealthy"""
        selector = StaticNodeSelector()
        
        # Mock unhealthy node
        selector._is_node_healthy = Mock(return_value=False)
        
        result = selector._can_accept_user("node-1")
        
        self.assertFalse(result)
    
    def test_can_accept_user_at_capacity(self):
        """Test node cannot accept user when at capacity"""
        selector = StaticNodeSelector()
        
        # Mock healthy node at capacity
        selector._is_node_healthy = Mock(return_value=True)
        self.firestore_mock.get_user_count_for_node.return_value = 100  # At max capacity
        
        result = selector._can_accept_user("node-1")
        
        self.assertFalse(result)
    
    def test_can_accept_user_nonexistent_node(self):
        """Test behavior with non-existent node"""
        selector = StaticNodeSelector()
        
        result = selector._can_accept_user("non-existent-node")
        
        self.assertFalse(result)
    
    def test_find_alternative_node_success(self):
        """Test finding alternative node when primary unavailable"""
        selector = StaticNodeSelector()
        
        # Mock primary node unavailable, alternative available
        def mock_can_accept(node_id):
            return node_id != "node-1"  # node-1 unavailable, others available
        
        selector._can_accept_user = Mock(side_effect=mock_can_accept)
        
        result = selector._find_alternative_node("test-user", "node-1")
        
        # Should return an alternative node
        self.assertIn(result, ["node-2", "node-3"])
        self.assertNotEqual(result, "node-1")
    
    def test_find_alternative_node_all_at_capacity(self):
        """Test behavior when all nodes are at capacity"""
        selector = StaticNodeSelector()
        
        # Mock all nodes unavailable
        selector._can_accept_user = Mock(return_value=False)
        
        # Mock capacity information for error message
        self.firestore_mock.get_user_count_for_node.return_value = 100
        
        with self.assertRaises(StorageCapacityException) as context:
            selector._find_alternative_node("test-user", "node-1")
        
        self.assertIn("All storage nodes at maximum capacity", str(context.exception))
    
    def test_is_node_healthy_recent_heartbeat(self):
        """Test node health check with recent heartbeat"""
        selector = StaticNodeSelector()
        
        # Mock recent heartbeat (within 5 minutes)
        current_time = int(time.time())
        recent_time = current_time - 60  # 1 minute ago
        self.redis_mock.get.return_value = str(recent_time).encode('utf-8')
        
        result = selector._is_node_healthy("node-1")
        
        self.assertTrue(result)
        self.redis_mock.get.assert_called_once_with("node_heartbeat:node-1")
    
    def test_is_node_healthy_stale_heartbeat(self):
        """Test node health check with stale heartbeat"""
        selector = StaticNodeSelector()
        
        # Mock stale heartbeat (over 5 minutes)
        current_time = int(time.time())
        stale_time = current_time - 400  # 6+ minutes ago
        self.redis_mock.get.return_value = str(stale_time).encode('utf-8')
        
        result = selector._is_node_healthy("node-1")
        
        self.assertFalse(result)
    
    def test_is_node_healthy_no_heartbeat(self):
        """Test node health check with no heartbeat"""
        selector = StaticNodeSelector()
        
        # Mock no heartbeat
        self.redis_mock.get.return_value = None
        
        result = selector._is_node_healthy("node-1")
        
        self.assertFalse(result)
    
    def test_is_node_healthy_redis_error(self):
        """Test node health check with Redis error"""
        selector = StaticNodeSelector()
        
        # Mock Redis error
        self.redis_mock.get.side_effect = Exception("Redis connection failed")
        
        result = selector._is_node_healthy("node-1")
        
        self.assertFalse(result)
    
    def test_get_node_hostname_existing(self):
        """Test getting hostname for existing node"""
        selector = StaticNodeSelector()
        
        result = selector.get_node_hostname("node-1")
        
        self.assertEqual(result, "node1.test.local")
    
    def test_get_node_hostname_nonexistent(self):
        """Test getting hostname for non-existent node"""
        selector = StaticNodeSelector()
        
        result = selector.get_node_hostname("unknown-node")
        
        self.assertEqual(result, "unknown-node.storage.local")
    
    def test_update_node_heartbeat(self):
        """Test updating node heartbeat"""
        selector = StaticNodeSelector()
        
        selector.update_node_heartbeat("node-1")
        
        # Verify Redis call
        self.redis_mock.set.assert_called_once()
        args = self.redis_mock.set.call_args
        self.assertEqual(args[0][0], "node_heartbeat:node-1")
        self.assertIsInstance(args[0][1], int)  # timestamp
        self.assertEqual(args[1]['ex'], 600)  # 10 minute TTL
        
        # Verify Firestore call
        self.firestore_mock.update_node_heartbeat.assert_called_once_with("node-1")
    
    def test_remove_user_node_mapping(self):
        """Test removing user node mapping"""
        selector = StaticNodeSelector()
        
        selector.remove_user_node_mapping("test-user")
        
        self.firestore_mock.remove_user_node_mapping.assert_called_once_with("test-user")
    
    def test_get_node_status(self):
        """Test getting node status"""
        selector = StaticNodeSelector()
        
        expected_status = {"node-1": {"healthy": True, "users": 50}}
        self.firestore_mock.get_all_node_health_status.return_value = expected_status
        
        result = selector.get_node_status()
        
        self.assertEqual(result, expected_status)
        self.firestore_mock.get_all_node_health_status.assert_called_once_with(selector.static_nodes)
    
    def test_get_users_for_node(self):
        """Test getting users for a specific node"""
        selector = StaticNodeSelector()
        
        expected_users = {"user1", "user2", "user3"}
        self.firestore_mock.get_users_for_node.return_value = expected_users
        
        result = selector.get_users_for_node("node-1")
        
        self.assertEqual(result, expected_users)
        self.firestore_mock.get_users_for_node.assert_called_once_with("node-1")


class TestNodeSelectorIntegration(unittest.TestCase):
    """Integration tests for node selector with realistic scenarios"""
    
    def setUp(self):
        """Set up integration test fixtures"""
        # Larger, more realistic configuration
        self.test_config = {
            "samba-node-1": {
                "hostname": "samba1.prod.local",
                "max_users": 1000
            },
            "samba-node-2": {
                "hostname": "samba2.prod.local", 
                "max_users": 1500
            },
            "samba-node-3": {
                "hostname": "samba3.prod.local",
                "max_users": 800
            }
        }
        
        self.env_patcher = patch.dict(os.environ, {
            'STATIC_NODE_CONFIG': json.dumps(self.test_config),
            'REDIS_URL': 'redis://localhost:6379/0'
        })
        self.env_patcher.start()
        
        self.redis_mock = Mock()
        self.redis_patcher = patch('node_selector.redis.Redis.from_url', return_value=self.redis_mock)
        self.redis_patcher.start()
        
        self.firestore_mock = Mock()
        self.firestore_patcher = patch('node_selector.firestore_client', self.firestore_mock)
        self.firestore_patcher.start()
    
    def tearDown(self):
        """Clean up integration test fixtures"""
        self.env_patcher.stop()
        self.redis_patcher.stop()
        self.firestore_patcher.stop()
    
    def test_load_balancing_distribution(self):
        """Test that users are distributed relatively evenly across nodes"""
        selector = StaticNodeSelector()
        
        # Mock no existing assignments and all nodes healthy with capacity
        self.firestore_mock.get_user_node_mapping.return_value = None
        selector._is_node_healthy = Mock(return_value=True)
        self.firestore_mock.get_user_count_for_node.return_value = 100
        
        # Assign 100 test users
        assignments = {}
        for i in range(100):
            user_id = f"user_{i:03d}"
            node = selector.assign_node_to_user(user_id)
            assignments[user_id] = node
        
        # Count assignments per node
        node_counts = {}
        for node in assignments.values():
            node_counts[node] = node_counts.get(node, 0) + 1
        
        # Verify all nodes got some assignments
        self.assertEqual(len(node_counts), 3)
        
        # Verify distribution is reasonably balanced (no node gets <10% or >60%)
        for count in node_counts.values():
            self.assertGreaterEqual(count, 10)  # At least 10%
            self.assertLessEqual(count, 60)     # At most 60%
    
    def test_consistent_hashing_stability(self):
        """Test that consistent hashing is stable across restarts"""
        # Create first selector instance
        selector1 = StaticNodeSelector()
        
        # Mock conditions
        self.firestore_mock.get_user_node_mapping.return_value = None
        selector1._is_node_healthy = Mock(return_value=True)
        self.firestore_mock.get_user_count_for_node.return_value = 100
        
        # Get assignments from first instance
        test_users = [f"test_user_{i}" for i in range(20)]
        assignments1 = {}
        for user in test_users:
            assignments1[user] = selector1.assign_node_to_user(user)
        
        # Create second selector instance (simulating restart)
        selector2 = StaticNodeSelector()
        selector2._is_node_healthy = Mock(return_value=True)
        
        # Reset mocks
        self.firestore_mock.reset_mock()
        self.firestore_mock.get_user_node_mapping.return_value = None
        self.firestore_mock.get_user_count_for_node.return_value = 100
        
        # Get assignments from second instance
        assignments2 = {}
        for user in test_users:
            assignments2[user] = selector2.assign_node_to_user(user)
        
        # Verify assignments are identical
        self.assertEqual(assignments1, assignments2)


if __name__ == '__main__':
    # Configure test runner
    unittest.main(verbosity=2, buffer=True)