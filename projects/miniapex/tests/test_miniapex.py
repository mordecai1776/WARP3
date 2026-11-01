import os
import sys
import unittest

from miniapex import artifact

class TestMiniapex(unittest.TestCase):
    def test_artifact_functionality(self):
        # Ensure that the artifact module is imported correctly
        artifact_module = artifact.Artifact
        
        # Define some test data
        test_data = {
            'key1': 'value1',
            'key2': 'value2'
        }
        
        # Call the artifact function with the test data
        result = artifact.artifact(test_data)
        
        # Assert that the result is as expected
        self.assertEqual(result, {'key1': 'value1', 'key2': 'value2'})

if __name__ == '__main__':
    unittest.main()
