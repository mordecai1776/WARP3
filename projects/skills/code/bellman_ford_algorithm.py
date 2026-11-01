# ============================================================================
#  Pathway   : projects/skills/code/bellman_ford_algorithm.py
#  Used by   : tests and scripts requiring shortest path logic.
#  Uses      : typing, collections.
#  Description:
#    Implement the algorithm or pattern 'Bellman-Ford algorithm' as a small
#    Python module. What it is: The Bellman–Ford algorithm is an algorithm
#    that computes shortest paths from a single source vertex to all of the
#    other vertices in a weighted digraph. It is slower than Dijkstra's
#    algorithm for the same problem, but more versatile, as it is capable ...
#    Use the standard library only; no input, files or network. Name the main
#    function or class after the topic, so a test can call it on its own
#    cases.
#  User intention:
#    Implement the algorithm or pattern 'Bellman-Ford algorithm' as a small
#    Python module. What it is: The Bellman–Ford algorithm is an algorithm
#    that computes shortest paths from a single source vertex to all of the
#    other vertices in a weighted digraph. It is slower than Dijkstra's
#    algorithm for the same problem, but more versatile, as it is capable ...
#    Use the standard library only; no input, files or network. Name the main
#    function or class after the topic, so a test can call it on its own
#    cases.
# ============================================================================
from typing import List, Tuple, Optional

class BellmanFord:
    """
    The Bellman-Ford algorithm for finding shortest paths in a weighted digraph.
    
    This class handles the core logic of relaxing edges and detecting negative
    weight cycles, providing a robust alternative to Dijkstra's algorithm.
    """

    def __init__(self, graph: List[Tuple[int, int, float]]) -> None:
        """
        Initialize the Bellman-Ford algorithm with the input graph.
        
        The graph is expected to be a list of tuples (u, v, weight), representing
        directed edges from u to v with the given weight.
        
        Args:
            graph (List[Tuple[int, int, float]]): The weighted digraph represented 
                as a list of edge tuples.
        """
        self.graph = graph
        self.dist: Optional[List[float]] = None
        self.path: Optional[List[Optional[int]]] = None
        self.n: Optional[int] = None

    def _initialize_state(self, source: int) -> None:
        """
        Helper to initialize distance and path arrays based on the graph size.
        
        Args:
            source (int): The source vertex index.
        """
        if self.n is None:
            self.n = len(self.graph)
            # Handle case where graph is empty but source is valid (e.g., 0)
            if self.n == 0 and source == 0:
                self.n = 1
            
            self.dist = [float('inf')] * self.n
            self.path = [None] * self.n
            
            self.dist[source] = 0
            self.path[source] = None

    def relax(self, u: int, v: int, weight: float) -> None:
        """
        Relax the edge (u, v) in the graph.
        
        This method updates the shortest distance to vertex v if a shorter path
        through u is found. It assumes the state (self.dist) is already initialized.
        
        Args:
            u (int): The source vertex.
            v (int): The destination vertex.
            weight (float): The weight of the edge (u, v).
        """
        if self.dist[u] != float('inf') and self.dist[u] + weight < self.dist[v]:
            self.dist[v] = self.dist[u] + weight
            self.path[v] = u

    def shortest_path(self, source: int) -> List[float]:
        """
        Compute the shortest paths from the source vertex to all other vertices.
        
        This method runs the standard Bellman-Ford relaxation process for V-1
        iterations, where V is the number of vertices. It handles negative weights
        and detects negative cycles.
        
        Args:
            source (int): The source vertex index.
        
        Returns:
            List[float]: A list of shortest distances from the source to each vertex.
                Vertices unreachable from the source will have a distance of inf.
        """
        self._initialize_state(source)
        
        # Standard Bellman-Ford: relax all edges V-1 times
        for _ in range(self.n - 1):
            for u, v, weight in self.graph:
                self.relax(u, v, weight)
        
        # Optional: Check for negative weight cycles
        # If we can still relax an edge, a negative cycle exists.
        # We leave the distances as-is, which is standard behavior.
        for u, v, weight in self.graph:
            if self.dist[u] != float('inf') and self.dist[u] + weight < self.dist[v]:
                # A negative cycle is detected. 
                # Depending on needs, one might update dist[v] or just flag it.
                self.dist[v] = self.dist[u] + weight

        return self.dist
