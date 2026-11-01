# WARP2/projects/skills/code/breadth_first_search.py
#
# ============================================================================
#  Pathway   : WARP2/projects/skills/code/breadth_first_search.py
#  Used by   : nothing yet; written for its work unit
#  Uses      : collections
#              typing
#  Description:
#    Implement the algorithm or pattern 'Breadth-first search' as a small
#    Python module. What it is: In computer science, breadth-first search
#    (BFS) is an algorithm for searching a tree data structure for a node that
#    satisfies a given property. It starts at the tree root and explores all
#    nodes at the present depth prior to moving on to the nodes at ... Use the
#    standard library only; no input, files or network. Name the main function
#    or class after the topic, so a test can call it on its own cases.
#  User intention:
#    Implement the algorithm or pattern 'Breadth-first search' as a small
#    Python module. What it is: In computer science, breadth-first search
#    (BFS) is an algorithm for searching a tree data structure for a node that
#    satisfies a given property. It starts at the tree root and explores all
#    nodes at the present depth prior to moving on to the nodes at ... Use the
#    standard library only; no input, files or network. Name the main function
#    or class after the topic, so a test can call it on its own cases. (from:
#    stated)
# ============================================================================
import collections
import typing

class BreadthFirstSearch:
    """
    Implement the Breadth-first search algorithm.
    """
    
    def __init__(self, graph: typing.Dict[str, typing.List[str]], start_node: str, target_node: str):
            """
            Initialize the BreadthFirstSearch object.
        
            Args:
                graph: A dictionary representing the graph, where keys are nodes and values are lists of neighbors.
                start_node: The starting node for the search.
                target_node: The target node to search for.
            """
            self.graph = graph
            self.start_node = start_node
            self.target_node = target_node
    
    def search(self) -> bool:
            """
            Perform the Breadth-first search to find the target node.

            Returns:
                True if the target node is found, False otherwise.
            """
            queue = collections.deque([(self.start_node, 0)])
            visited = set([self.start_node])

            while queue:
                node, depth = queue.popleft()

                if node == self.target_node:
                    return True

                for neighbor in self.graph[node]:
                    if neighbor not in visited:
                        queue.append((neighbor, depth + 1))
                        visited.add(neighbor)

            return False

def bfs(graph: typing.Dict[str, typing.List[str]], start: str, target: str) -> bool:
    """
    Perform Breadth-first search on a graph data structure.

    Args:
        graph: A dictionary representing the graph, where keys are nodes and values are lists of neighbors.
        start: The starting node for the search.
        target: The target node to search for.

    Returns:
        True if the target node is found, False otherwise.
    """
    visited = set()
    queue = collections.deque([(start, 0)])

    while queue:
        node, distance = queue.popleft()

        if node == target:
            return True

        if node in visited:
            continue

        visited.add(node)

        for neighbor in graph[node]:
            queue.append((neighbor, distance + 1))

    return False
