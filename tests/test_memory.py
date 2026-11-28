
import pytest
from voice_flow.memory import CorrectionMemory

@pytest.fixture
def memory(tmp_path):
    memory_file = tmp_path / "memory.json"
    return CorrectionMemory(path=str(memory_file))

def test_remember_and_apply(memory: CorrectionMemory):
    memory.remember("this is a test", "this is a corrected test")
    assert memory.apply("this is a test") == "this is a corrected test"

def test_forget(memory: CorrectionMemory):
    memory.remember("this is a test", "this is a corrected test")
    memory.forget("this is a test")
    assert memory.apply("this is a test") == "this is a test"

def test_normalize(memory: CorrectionMemory):
    memory.remember("  THIS IS   A  TEST  ", "this is a corrected test")
    assert memory.apply("this is a test") == "this is a corrected test"

def test_no_correction(memory: CorrectionMemory):
    assert memory.apply("this is a test") == "this is a test"

def test_save_and_load(tmp_path):
    memory_file = tmp_path / "memory.json"
    memory1 = CorrectionMemory(path=str(memory_file))
    memory1.remember("test", "corrected test")
    memory1.save()

    memory2 = CorrectionMemory(path=str(memory_file))
    assert memory2.apply("test") == "corrected test"
