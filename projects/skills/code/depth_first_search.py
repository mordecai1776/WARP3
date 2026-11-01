# WARP2/projects/skills/code/depth_first_search.py
#
# ============================================================================
#  Pathway   : WARP2/projects/skills/code/depth_first_search.py
#  Used by   : nothing yet; written for its work unit
#  Uses      : typing
#  Description:
#    Implement the algorithm or pattern 'Depth-first search' as a small Python
#    module. What it is: In computer science, depth-first search (DFS) is an
#    algorithm for traversing or searching tree or graph data structures. The
#    algorithm starts at the root node and explores as far as possible along
#    each branch before backtracking. Extra memory, usuall... Use the standard
#    library only; no input, files or network. Name the main function or class
#    after the topic, so a test can call it on its own cases.
#  User intention:
#    Implement the algorithm or pattern 'Depth-first search' as a small Python
#    module. What it is: In computer science, depth-first search (DFS) is an
#    algorithm for traversing or searching tree or graph data structures. The
#    algorithm starts at the root node and explores as far as possible along
#    each branch before backtracking. Extra memory, usuall... Use the standard
#    library only; no input, files or network. Name the main function or class
#    after the topic, so a test can call it on its own cases. (from: stated)
# ============================================================================
from typing import List, Set, Dict, Any

class DepthFirstSearch:
    """
    Implement the Depth-First Search algorithm for traversing tree or graph data structures.
    """
    
    def __init__(self):
        """
        Initialize the DepthFirstSearch object.
        """
        self.visited = set()
        self.stack = []
    
    def search(self, graph: Dict[int, List[int]], start: int) -> Set[int]:
        """
        Perform the Depth-First Search traversal on the given graph starting from the specified node.

        Args:
            graph (Dict[int, List[int]]): Adjacency list representation of the graph.
            start (int): The starting node for the traversal.

        Returns:
            Set[int]: The set of nodes visited during the traversal.
        """
        visited = set()
        stack = [start]

        while stack:
            node = stack.pop()
            if node not in visited:
                visited.add(node)
                stack.extend(reversed(graph[node]))

        return visited

# Example usage:
if __name__ == "__main__":
    # Define a graph as an adjacency list
    graph = {
        0: [1, 2],
        1: [0, 3],
        2: [0, 3],
        3: [1, 2, 4],
        4: [3]
    }
    
    # Create an instance of DepthFirstSearch
    dfs = DepthFirstSearch()
    
    # Perform DFS starting from node 0
    result = dfs.search(graph, 0)
    
    # Print the result
    print("Visited nodes:", result)
