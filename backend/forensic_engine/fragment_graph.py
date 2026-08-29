import uuid
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set, Tuple, BinaryIO
from .signatures import Signatures
from .hashing import calculate_sha256

# Configurable Limits
MAX_FRAGMENTS_PER_CANDIDATE = 100
MAX_GRAPH_EDGES = 1000
MAX_CANDIDATE_PATHS = 1000

class ResourceLimitExceeded(Exception):
    pass

@dataclass
class FragmentNode:
    fragment_id: str
    source_offset: int
    length: int
    format: str
    source_type: str
    logical_offset: int
    physical_offset: int
    mft_reference: Optional[int]
    hash: Optional[str]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "fragment_id": self.fragment_id,
            "source_offset": self.source_offset,
            "length": self.length,
            "format": self.format,
            "source_type": self.source_type,
            "logical_offset": self.logical_offset,
            "physical_offset": self.physical_offset,
            "mft_reference": self.mft_reference,
            "hash": self.hash,
            "metadata": self.metadata
        }

@dataclass
class FragmentEdge:
    source_fragment: str
    target_fragment: str
    compatibility_score: float
    relationship: str
    reason: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_fragment": self.source_fragment,
            "target_fragment": self.target_fragment,
            "compatibility_score": self.compatibility_score,
            "relationship": self.relationship,
            "reason": self.reason
        }

@dataclass
class ReconstructionPath:
    nodes: List[FragmentNode]
    edges: List[FragmentEdge]
    confidence_score: float
    confidence_level: str
    reasons: List[str]
    status: str
    total_length: int

class CompatibilityEngine:
    def __init__(self, file_obj: BinaryIO, format_type: str):
        self.file_obj = file_obj
        self.format_type = format_type

    def evaluate_edge(self, node_a: FragmentNode, node_b: FragmentNode) -> Optional[FragmentEdge]:
        # Rule 1: NTFS Data-Run Logical Continuation
        if (node_a.source_type == "NTFS_EXTENT" and node_b.source_type == "NTFS_EXTENT"):
            if node_a.mft_reference == node_b.mft_reference and node_a.mft_reference is not None:
                if node_a.logical_offset + node_a.length == node_b.logical_offset:
                    return FragmentEdge(
                        source_fragment=node_a.fragment_id,
                        target_fragment=node_b.fragment_id,
                        compatibility_score=1.0,
                        relationship="NTFS_EXTENT_CONTINUATION",
                        reason="NTFS DATA run indicates exact logical continuation."
                    )
        
        # Rule 2: Overlap/Conflict
        # If logical offsets overlap, it's a conflict
        a_start = node_a.logical_offset
        a_end = node_a.logical_offset + node_a.length
        b_start = node_b.logical_offset
        b_end = node_b.logical_offset + node_b.length
        
        if (a_start < b_end and b_start < a_end):
            return FragmentEdge(
                source_fragment=node_a.fragment_id,
                target_fragment=node_b.fragment_id,
                compatibility_score=0.0,
                relationship="CONFLICT",
                reason=f"Fragments overlap at logical space {max(a_start, b_start)} - {min(a_end, b_end)}."
            )
            
        # Rule 3: Format-Specific Compatibility
        # If A ends right where B starts (assuming contiguous physical or NTFS)
        # We also need to read bytes to verify structural compatibility if needed
        # For this version, logical continuity is primary.
        if a_end == b_start:
            return FragmentEdge(
                source_fragment=node_a.fragment_id,
                target_fragment=node_b.fragment_id,
                compatibility_score=0.8,
                relationship="LOGICAL_CONTINUATION",
                reason="Fragments are logically adjacent without overlap."
            )
            
        return None
        
    def is_path_complete(self, nodes: List[FragmentNode]) -> Tuple[bool, bool, str]:
        # Returns: (has_start, has_end, message)
        if not nodes:
            return False, False, "Empty path"
            
        # Sort nodes logically just to be sure, though they should be sequential
        sorted_nodes = sorted(nodes, key=lambda n: n.logical_offset)
        
        first_node = sorted_nodes[0]
        last_node = sorted_nodes[-1]
        
        has_start = False
        has_end = False
        
        # Read the start of the first node
        try:
            self.file_obj.seek(first_node.physical_offset)
            start_data = self.file_obj.read(min(first_node.length, 32))
            
            self.file_obj.seek(last_node.physical_offset + last_node.length - 32)
            if self.file_obj.tell() < 0: self.file_obj.seek(0)
            end_data = self.file_obj.read(32)
        except Exception:
            return False, False, "Evidence read failure during validation"
            
        if self.format_type == "JPEG":
            if start_data.startswith(Signatures.JPEG_START): has_start = True
            if Signatures.JPEG_END in end_data: has_end = True
        elif self.format_type == "PNG":
            if start_data.startswith(Signatures.PNG_START): has_start = True
            if Signatures.PNG_END in end_data: has_end = True
        elif self.format_type == "PDF":
            if start_data.startswith(Signatures.PDF_START): has_start = True
            if Signatures.PDF_END in end_data: has_end = True
        else:
            # Unknown format, consider valid if structural validation is bypassed
            has_start = True
            has_end = True
            
        if has_start and has_end:
            return True, True, "Valid start and end markers found"
        elif has_start:
            return True, False, "Missing end marker"
        else:
            return False, False, "Invalid start marker"

class FragmentGraph:
    def __init__(self, file_obj: BinaryIO, format_type: str):
        self.nodes: Dict[str, FragmentNode] = {}
        self.edges: List[FragmentEdge] = []
        self.file_obj = file_obj
        self.format_type = format_type
        self.engine = CompatibilityEngine(file_obj, format_type)
        
    def add_node(self, node: FragmentNode):
        if len(self.nodes) >= MAX_FRAGMENTS_PER_CANDIDATE:
            raise ResourceLimitExceeded("Maximum fragments per candidate exceeded")
        self.nodes[node.fragment_id] = node
        
    def compute_edges(self):
        node_list = list(self.nodes.values())
        # Sort deterministically by logical offset, then physical
        node_list.sort(key=lambda n: (n.logical_offset, n.physical_offset))
        
        for i in range(len(node_list)):
            for j in range(i + 1, len(node_list)):
                if len(self.edges) >= MAX_GRAPH_EDGES:
                    raise ResourceLimitExceeded("Maximum graph edges exceeded")
                
                edge = self.engine.evaluate_edge(node_list[i], node_list[j])
                if edge:
                    self.edges.append(edge)
                    
    def find_best_path(self) -> ReconstructionPath:
        if not self.nodes:
            return ReconstructionPath([], [], 0.0, "LOW", ["No fragments"], "FAILED", 0)
            
        self.compute_edges()
        
        # Simple pathfinding:
        # For phase 19, find all paths that follow LOGICAL_CONTINUATION or NTFS_EXTENT_CONTINUATION
        # without CONFLICT.
        
        valid_edges = [e for e in self.edges if e.relationship != "CONFLICT"]
        adj: Dict[str, List[FragmentEdge]] = {nid: [] for nid in self.nodes}
        for e in valid_edges:
            adj[e.source_fragment].append(e)
            
        # Deterministic sorting of edges
        for nid in adj:
            adj[nid].sort(key=lambda e: (e.compatibility_score, e.target_fragment), reverse=True)
            
        paths = []
        
        def dfs(current_id: str, current_path: List[str], current_edges: List[FragmentEdge], visited: Set[str]):
            if len(paths) >= MAX_CANDIDATE_PATHS:
                raise ResourceLimitExceeded("Maximum candidate paths exceeded")
                
            is_endpoint = True
            for edge in adj[current_id]:
                if edge.target_fragment not in visited:
                    is_endpoint = False
                    visited.add(edge.target_fragment)
                    dfs(edge.target_fragment, current_path + [edge.target_fragment], current_edges + [edge], visited)
                    visited.remove(edge.target_fragment)
            
            if is_endpoint:
                paths.append((list(current_path), list(current_edges)))
                
        # Start DFS from nodes with no incoming valid edges (roots)
        targets = {e.target_fragment for e in valid_edges}
        roots = [nid for nid in self.nodes if nid not in targets]
        
        # Sort deterministically
        roots.sort()
        
        for root in roots:
            dfs(root, [root], [], {root})
            
        # Rank paths deterministically
        # Score = Sum of node lengths + Edge scores + Complete Structure Bonus
        ranked_paths = []
        for p_nodes_ids, p_edges in paths:
            p_nodes = [self.nodes[nid] for nid in p_nodes_ids]
            
            # Check for conflict in this path just in case
            conflict = False
            for i in range(len(p_nodes)):
                for j in range(i+1, len(p_nodes)):
                    if p_nodes[i].logical_offset < p_nodes[j].logical_offset + p_nodes[j].length and p_nodes[j].logical_offset < p_nodes[i].logical_offset + p_nodes[i].length:
                        conflict = True
            if conflict:
                continue
                
            has_start, has_end, val_msg = self.engine.is_path_complete(p_nodes)
            
            score = 0.0
            total_length = sum(n.length for n in p_nodes)
            
            score += total_length * 0.0001 # tiny weight for length
            
            reasons = []
            if has_start and has_end:
                score += 1000.0
                reasons.append(val_msg)
            elif has_start:
                score += 500.0
                reasons.append(val_msg)
                
            for e in p_edges:
                if e.relationship == "NTFS_EXTENT_CONTINUATION":
                    score += 100.0
                    reasons.append(e.reason)
                elif e.relationship == "LOGICAL_CONTINUATION":
                    score += 50.0
                    reasons.append(e.reason)
                    
            # Deduplicate reasons deterministically
            reasons = list(dict.fromkeys(reasons))
            
            ranked_paths.append({
                "nodes": p_nodes,
                "edges": p_edges,
                "score": score,
                "total_length": total_length,
                "has_start": has_start,
                "has_end": has_end,
                "reasons": reasons
            })
            
        if not ranked_paths:
            return ReconstructionPath([], [], 0.0, "LOW", ["No valid non-conflicting paths found"], "FAILED", 0)
            
        # Sort paths by score DESC, then total length DESC, then first node physical offset ASC
        ranked_paths.sort(key=lambda x: (x["score"], x["total_length"], -x["nodes"][0].physical_offset), reverse=True)
        
        # Check for ambiguity (Top 2 paths have same score and length)
        if len(ranked_paths) > 1:
            if ranked_paths[0]["score"] == ranked_paths[1]["score"] and ranked_paths[0]["total_length"] == ranked_paths[1]["total_length"]:
                # Ambiguous
                return ReconstructionPath(
                    nodes=ranked_paths[0]["nodes"],
                    edges=ranked_paths[0]["edges"],
                    confidence_score=0.5,
                    confidence_level="MEDIUM",
                    reasons=["AMBIGUOUS: Multiple equally valid reconstruction paths exist."] + ranked_paths[0]["reasons"],
                    status="AMBIGUOUS",
                    total_length=ranked_paths[0]["total_length"]
                )
                
        best = ranked_paths[0]
        
        # Determine status and confidence
        if best["has_start"] and best["has_end"]:
            status = "COMPLETE"
            conf_val = 0.95
            conf_level = "VERY HIGH"
            if any(e.relationship == "NTFS_EXTENT_CONTINUATION" for e in best["edges"]):
                conf_val = 0.99
                best["reasons"].append("NTFS mapping provides absolute physical proof.")
        elif best["has_start"]:
            if self.format_type == "PNG":
                status = "FAILED"
                conf_val = 0.0
                conf_level = "LOW"
                best["reasons"].append("PNG chunk structure invalid, IEND missing.")
            else:
                status = "PARTIAL"
                conf_val = 0.75
                conf_level = "HIGH"
                best["reasons"].append("Truncated file, missing end marker.")
        else:
            status = "FAILED"
            conf_val = 0.0
            conf_level = "LOW"
            best["reasons"].append("Structurally invalid start marker.")
            
        return ReconstructionPath(
            nodes=best["nodes"],
            edges=best["edges"],
            confidence_score=conf_val,
            confidence_level=conf_level,
            reasons=best["reasons"],
            status=status,
            total_length=best["total_length"]
        )
