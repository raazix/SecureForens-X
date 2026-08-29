import pytest
import os
import uuid
from typing import List

from forensic_engine.fragment_graph import (
    FragmentNode,
    FragmentEdge,
    FragmentGraph,
    CompatibilityEngine,
    ResourceLimitExceeded,
    MAX_CANDIDATE_PATHS
)
from forensic_engine.signatures import Signatures

# Helper to create a dummy evidence file
@pytest.fixture
def dummy_evidence(tmp_path):
    path = tmp_path / "evidence.dd"
    # Create a 1MB zeroed file
    with open(path, "wb") as f:
        f.write(b'\x00' * (1024 * 1024))
        
    # Write some signatures to specific locations to satisfy checks
    # JPEG
    with open(path, "r+b") as f:
        f.seek(0)
        f.write(Signatures.JPEG_START)
        f.seek(100 - len(Signatures.JPEG_END))
        f.write(Signatures.JPEG_END)
        
        # PNG
        f.seek(200)
        f.write(Signatures.PNG_START)
        f.seek(300 - len(Signatures.PNG_END))
        f.write(Signatures.PNG_END)
        
        # PDF
        f.seek(400)
        f.write(Signatures.PDF_START)
        f.seek(500 - len(Signatures.PDF_END))
        f.write(Signatures.PDF_END)
        
    return str(path)

def test_node_creation():
    node = FragmentNode(
        fragment_id="FRAG-1",
        source_offset=0,
        length=100,
        format="JPEG",
        source_type="SIGNATURE_CARVE",
        logical_offset=0,
        physical_offset=0,
        mft_reference=None,
        hash=None
    )
    assert node.fragment_id == "FRAG-1"

def test_edge_creation():
    edge = FragmentEdge(
        source_fragment="FRAG-1",
        target_fragment="FRAG-2",
        compatibility_score=1.0,
        relationship="LOGICAL_CONTINUATION",
        reason="Test"
    )
    assert edge.source_fragment == "FRAG-1"

def test_graph_creation(dummy_evidence):
    graph = FragmentGraph(dummy_evidence, "JPEG")
    node = FragmentNode("F1", 0, 100, "JPEG", "NTFS_EXTENT", 0, 0, 1, None)
    graph.add_node(node)
    assert len(graph.nodes) == 1

def test_ntfs_extent_continuation(dummy_evidence):
    graph = FragmentGraph(dummy_evidence, "JPEG")
    node1 = FragmentNode("F1", 0, 50, "JPEG", "NTFS_EXTENT", 0, 0, 42, None)
    node2 = FragmentNode("F2", 100, 50, "JPEG", "NTFS_EXTENT", 50, 100, 42, None)
    graph.add_node(node1)
    graph.add_node(node2)
    
    path = graph.find_best_path()
    assert len(path.nodes) == 2
    assert len(path.edges) == 1
    assert path.edges[0].relationship == "NTFS_EXTENT_CONTINUATION"

def test_conflict_detection(dummy_evidence):
    graph = FragmentGraph(dummy_evidence, "JPEG")
    node1 = FragmentNode("F1", 0, 50, "JPEG", "NTFS_EXTENT", 0, 0, 42, None)
    node2 = FragmentNode("F2", 100, 50, "JPEG", "NTFS_EXTENT", 25, 100, 42, None) # Overlaps logically
    graph.add_node(node1)
    graph.add_node(node2)
    
    graph.compute_edges()
    assert any(e.relationship == "CONFLICT" for e in graph.edges)

def test_ambiguity_handling(dummy_evidence):
    graph = FragmentGraph(dummy_evidence, "JPEG")
    # Two perfectly identical nodes except physical offset, neither having signatures so they tie.
    node1 = FragmentNode("F1", 0, 50, "JPEG", "SIGNATURE_CARVE", 0, 50, None, None)
    node2 = FragmentNode("F2", 0, 50, "JPEG", "SIGNATURE_CARVE", 0, 60, None, None)
    graph.add_node(node1)
    graph.add_node(node2)
    
    path = graph.find_best_path()
    assert path.status == "AMBIGUOUS"

def test_complete_reconstruction(dummy_evidence):
    with open(dummy_evidence, "rb") as f:
        graph = FragmentGraph(f, "JPEG")
        node1 = FragmentNode("F1", 0, 100, "JPEG", "NTFS_EXTENT", 0, 0, 1, None)
        graph.add_node(node1)

        path = graph.find_best_path()
        assert path.status == "COMPLETE"
    assert path.confidence_level == "VERY HIGH"

def test_partial_reconstruction(dummy_evidence):
    with open(dummy_evidence, "rb") as f:
        graph = FragmentGraph(f, "JPEG")
        # missing end marker for JPEG
        # The dummy evidence has JPEG_END at 100, so let's cut at 50
        node1 = FragmentNode("F1", 0, 50, "JPEG", "NTFS_EXTENT", 0, 0, 1, None)
        graph.add_node(node1)

        path = graph.find_best_path()
        assert path.status == "PARTIAL"

def test_failed_reconstruction(dummy_evidence):
    with open(dummy_evidence, "rb") as f:
        graph = FragmentGraph(f, "JPEG")
        # We need an invalid start marker. 
        # offset 50 has zeros, not a start marker
        node1 = FragmentNode("F1", 50, 50, "JPEG", "NTFS_EXTENT", 0, 50, 1, None)
        graph.add_node(node1)
        
        path = graph.find_best_path()
        assert path.status == "FAILED"

def test_determinism_test(dummy_evidence):
    def run_simulation():
        with open(dummy_evidence, "rb") as f:
            graph = FragmentGraph(f, "JPEG")
        # Add nodes in out-of-order sequence to ensure it deterministically sorts
        graph.add_node(FragmentNode("F3", 0, 20, "JPEG", "NTFS_EXTENT", 40, 40, 1, None))
        graph.add_node(FragmentNode("F2", 0, 20, "JPEG", "NTFS_EXTENT", 20, 20, 1, None))
        graph.add_node(FragmentNode("F1", 0, 20, "JPEG", "NTFS_EXTENT", 0, 0, 1, None))
        return graph.find_best_path()
        
    first_run = run_simulation()
    
    for _ in range(10):
        subsequent = run_simulation()
        assert [n.fragment_id for n in first_run.nodes] == [n.fragment_id for n in subsequent.nodes]
        assert [e.source_fragment for e in first_run.edges] == [e.source_fragment for e in subsequent.edges]
        assert first_run.confidence_score == subsequent.confidence_score
        assert first_run.status == subsequent.status
        assert first_run.reasons == subsequent.reasons

def test_cyclic_relationship(dummy_evidence):
    with open(dummy_evidence, "rb") as f:
        graph = FragmentGraph(f, "JPEG")
    # Manually inject a cyclic edge just to test DFS safety
    node1 = FragmentNode("F1", 0, 50, "JPEG", "NTFS_EXTENT", 0, 0, 1, None)
    node2 = FragmentNode("F2", 50, 50, "JPEG", "NTFS_EXTENT", 50, 50, 1, None)
    graph.add_node(node1)
    graph.add_node(node2)
    
    # Normally this wouldn't happen, but we can force it
    graph.edges.append(FragmentEdge("F1", "F2", 1.0, "TEST", "test"))
    graph.edges.append(FragmentEdge("F2", "F1", 1.0, "TEST", "test"))
    
    try:
        graph.find_best_path() # Should not infinite loop due to visited set in DFS
    except Exception as e:
        pytest.fail(f"Cyclic graph crashed pathfinding: {e}")

def test_resource_limits(dummy_evidence):
    with open(dummy_evidence, "rb") as f:
        graph = FragmentGraph(f, "JPEG")
    
    try:
        for i in range(150): # > MAX_FRAGMENTS_PER_CANDIDATE
            graph.add_node(FragmentNode(f"F{i}", 0, 10, "JPEG", "NTFS_EXTENT", i*10, i*10, 1, None))
        pytest.fail("Should have raised limit exceeded")
    except ResourceLimitExceeded:
        pass
