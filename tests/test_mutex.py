import unittest
from src.mutex import SingleInstanceMutex

class TestSingleInstanceMutex(unittest.TestCase):
    def test_mutex_acquire_and_release(self):
        m1 = SingleInstanceMutex("Test_FileSorter_Mutex_Unit1")
        self.assertTrue(m1.acquire(show_alert=False))

        # Second instance with same name should fail to acquire
        m2 = SingleInstanceMutex("Test_FileSorter_Mutex_Unit1")
        self.assertFalse(m2.acquire(show_alert=False))

        # Release first instance
        m1.release()

        # Now m3 should be able to acquire
        m3 = SingleInstanceMutex("Test_FileSorter_Mutex_Unit1")
        self.assertTrue(m3.acquire(show_alert=False))
        m3.release()

if __name__ == "__main__":
    unittest.main()
