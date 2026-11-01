# WARP2/projects/skills/code/topological_sorting.py
#
# ============================================================================
#  Pathway   : WARP2/projects/skills/code/topological_sorting.py
#  Used by   : nothing yet — it is new.
#  Uses      : typing.
#  Description:
#    Implement the algorithm or pattern 'Topological sorting' as a small
#    Python module. What it is: In computer science, a topological sort or
#    topological ordering of a directed graph is a linear ordering of its
#    vertices such that for every directed edge (u,v) from vertex u to vertex
#    v, u comes before v in the ordering. For instance, the vertices o... Use
#    the standard library only; no input, files or network. Name the main
#    function or class after the topic, so a test can call it on its own
#    cases.
#  User intention:
#    Implement the algorithm or pattern 'Topological sorting' as a small
#    Python module. What it is: In computer science, a topological sort or
#    topological ordering of a directed graph is a linear ordering of its
#    vertices such that for every directed edge (u,v) from vertex u to vertex
#    v, u comes before v in the ordering. For instance, the vertices o... Use
#    the standard library only; no input, files or network. Name the main
#    function or class after the topic, so a test can call it on its own
#    cases. (from stated)
# ============================================================================
"""
projects/skills/code/topological_sorting.py
Use: Topological sorting as a small Python module.
What it is: In computer science, a topological sort or topological ordering of a directed graph is a linear ordering of its vertices such that for every directed edge (u,v) from vertex u to vertex v, u comes before v in the ordering.
Use the standard library only; no input, files or network.
Name the main function or class after the topic, so a test can call it on its own cases.
"""

from typing import List, Dict, Tuple

def topological_sort(vertices: List[str], edges: Dict[str, List[str]]) -> List[str]:
    """
    Intention: Implement the topological sorting algorithm.
    """
    visited = set()
    stack = []
    for vertex in vertices:
        if vertex not in visited:
            if not topological_sort_util(vertex, visited, stack, edges):
                return []
    return stack[::-1]

def topological_sort_util(v: str, visited: set, stack: List[str], graph: Dict[str, List[str]]):
    """
    Intention: Utility function for topological sorting.
    """
    visited.add(v)
    for neighbour in graph[v]:
        if neighbour not in visited:
            topological_sort_util(neighbour, visited, stack, graph)
        elif neighbour in stack:
            raise Exception("Graph is not a DAG (Directed Acyclic Graph), topological sorting not possible.")
    stack.insert(0, v)

def is_cyclic(v: str, visited: set, rec_stack: set, graph: Dict[str, List[str]]):
    """
    Intention: Check if the graph contains a cycle.
    """
    visited.add(v)
    rec_stack.add(v)

    for neighbour in graph.get(v, []):
        if neighbour not in visited:
            if is_cyclic(neighbour, visited, rec_stack, graph):
                return True
        elif neighbour in rec_stack:
            return True

    rec_stack.remove(v)
    return False

def topological_sort_util_wrapper(v: str, visited: set, stack: List[str], graph: Dict[str, List[str]]):
    """
    Intention: Wrapper for the topological sort utility function.
    """
    visited.add(v)
    for neighbour in graph[v]:
        if neighbour not in visited:
            if not topological_sort_util_wrapper(neighbour, visited, stack, graph):
                return False
        elif neighbour in stack:
            return False
    stack.append(v)
    return True

def topological_sort_wrapper(vertices: List[str], edges: Dict[str, List[str]]) -> List[str]:
    """
    Intention: Main function to call the topological sort.
    """
    visited = set()
    stack = []
    for vertex in vertices:
        if vertex not in visited:
            if not topological_sort_util_wrapper(vertex, visited, stack, edges):
                return []
    return stack[::-1]