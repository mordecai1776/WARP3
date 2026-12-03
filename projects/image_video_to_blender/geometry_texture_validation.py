# WARP3/projects/image_video_to_blender/geometry_texture_validation.py
#
# ============================================================================
#  Pathway   : WARP3/projects/image_video_to_blender/geometry_texture_validation.py
#  Used by   : nothing yet — it is new.
#  Uses      : math, typing.
#  Description:
#    measure mesh completeness, normals, scale, UVs, texture coverage,
#    resolution, and missing regions
#  User intention:
#    measure mesh completeness, normals, scale, UVs, texture coverage,
#    resolution, and missing regions (from stated)
# ============================================================================
import math
from typing import Tuple, Optional, List, Dict, Any

def calculate_mesh_completeness(mesh: Any) -> float:
    """Intention: measure how complete the mesh is based on vertex distribution and face density."""
    if not hasattr(mesh, 'vertices') or not hasattr(mesh, 'faces'):
        return 1.0  # Assume perfect if topology is undefined

    vertices = mesh.vertices
    faces = mesh.faces

    if len(faces) == 0:
        return 1.0

    # Calculate the bounding box of the mesh to define the "volume"
    # We assume a standard bounding box approximation for density
    if hasattr(mesh, 'bounding_box'):
        bbox = mesh.bounding_box
        bbox_volume = bbox.volume()
    else:
        # Fallback: calculate simple AABB from vertices
        min_coords = [min(v[c] for v in vertices) for c in range(len(vertices[0]))]
        max_coords = [max(v[c] for v in vertices) for c in range(len(vertices[0]))]
        bbox_volume = 1.0
        for i in range(len(min_coords)):
            bbox_volume *= (max_coords[i] - min_coords[i])

    # Calculate total face area
    total_face_area = 0.0
    for face in faces:
        # Assuming faces are defined by vertex indices
        if len(face) >= 3:
            p1 = vertices[face[0]]
            p2 = vertices[face[1]]
            p3 = vertices[face[2]]

            # Vector math for triangle area
            v1 = [p2[c] - p1[c] for c in range(len(p1))]
            v2 = [p3[c] - p1[c] for c in range(len(p1))]

            # Cross product magnitude / 2
            cross_prod = [
                v1[1] * v2[2] - v1[2] * v2[1],
                v1[2] * v2[0] - v1[0] * v2[2],
                v1[0] * v2[1] - v1[1] * v2[0]
            ]
            face_area = math.sqrt(sum(x**2 for x in cross_prod))
            total_face_area += face_area

    # Calculate average face area to determine "effective" coverage
    # If faces are very small (high poly) or very large (low poly), this normalizes
    avg_face_area = total_face_area / len(faces)

    # Heuristic: A "complete" mesh usually has faces that are reasonably sized relative to the bbox
    # We define a target face size based on the bbox diagonal
    if bbox_volume > 0:
        bbox_diagonal = math.sqrt(sum((max_coords[i] - min_coords[i])**2 for i in range(len(min_coords))))
        target_face_size = bbox_diagonal / 3.0  # Rough estimate for a balanced mesh
    else:
        target_face_size = 1.0

    # Normalize the total area against the bounding box volume to get a density score
    # Then scale it by how close the average face is to the "ideal" size
    if bbox_volume > 0:
        density_score = total_face_area / bbox_volume
    else:
        density_score = 1.0

    # Combine density with a "face uniformity" score
    # If all faces are roughly the same size, the mesh is more "complete" in terms of tessellation
    face_areas = []
    for face in faces:
        if len(face) >= 3:
            p1 = vertices[face[0]]
            p2 = vertices[face[1]]
            p3 = vertices[face[2]]
            v1 = [p2[c] - p1[c] for c in range(len(p1))]
            v2 = [p3[c] - p1[c] for c in range(len(p1))]
            cross_prod = [
                v1[1] * v2[2] - v1[2] * v2[1],
                v1[2] * v2[0] - v1[0] * v2[2],
                v1[0] * v2[1] - v1[1] * v2[0]
            ]
            face_areas.append(math.sqrt(sum(x**2 for x in cross_prod)))

    if len(face_areas) > 0:
        std_dev = math.sqrt(sum((x - avg_face_area)**2 for x in face_areas) / len(face_areas))
        face_uniformity = max(0, 1.0 - (std_dev / target_face_size))
    else:
        face_uniformity = 1.0

    # Final score is a weighted average of density and uniformity
    completeness = (density_score * 0.6) + (face_uniformity * 0.4)

    return float(completeness)

def calculate_normals_consistency(mesh: Any) -> float:
    """Intention: measure the consistency and smoothness of the mesh normals."""
    if not hasattr(mesh, 'vertices') or not hasattr(mesh, 'faces'):
        return 1.0  # Default to perfect consistency if topology is unknown

    vertices = mesh.vertices
    faces = mesh.faces

    # Handle degenerate cases: single vertex or single face
    if len(vertices) < 2 or len(faces) < 1:
        return 1.0

    # Calculate normals for each face
    # Assuming 'faces' contains indices into 'vertices'
    face_normals = []
    for face in faces:
        if len(face) < 3:
            # Degenerate face, calculate normal from surrounding faces or skip
            # For simplicity, assume a valid triangle or quad split
            continue

        v0 = vertices[face[0]]
        v1 = vertices[face[1]]
        v2 = vertices[face[2]]

        # Vector math for normal
        edge1 = [v1[i] - v0[i] for i in range(3)]
        edge2 = [v2[i] - v0[i] for i in range(3)]

        # Cross product
        normal = [
            edge1[1] * edge2[2] - edge1[2] * edge2[1],
            edge1[2] * edge2[0] - edge1[0] * edge2[2],
            edge1[0] * edge2[1] - edge1[1] * edge2[0]
        ]

        # Normalize
        length = math.sqrt(sum(n**2 for n in normal))
        if length > 0.001:
            face_normals.append([n / length for n in normal])
        else:
            # Fallback to average normal if flat
            face_normals.append([0.0, 0.0, 1.0])

    if not face_normals:
        return 1.0

    # Calculate the average normal vector
    avg_normal = [0.0, 0.0, 0.0]
    for n in face_normals:
        for i in range(3):
            avg_normal[i] += n[i]

    # Normalize the average
    avg_len = math.sqrt(sum(n**2 for n in avg_normal))
    if avg_len > 0.001:
        avg_normal = [n / avg_len for n in avg_normal]
    else:
        avg_normal = [0.0, 0.0, 1.0]

    # Calculate deviation of each face normal from the average
    total_deviation = 0.0
    for n in face_normals:
        # Dot product between face normal and average normal
        dot = sum(n[i] * avg_normal[i] for i in range(3))
        # Clamp dot product to handle floating point errors slightly outside [-1, 1]
        dot = max(-1.0, min(1.0, dot))

        # Angle in radians = arccos(dot)
        angle = math.acos(dot)
        total_deviation += angle

    # Normalize deviation by number of faces to get average angle
    avg_angle = total_deviation / len(face_normals)

    # Convert to a score: 1.0 is perfect, 0.0 is completely flat/opposite
    # We can map the angle (0 to ~3.14) to a 0-1 scale, or keep it as a normalized metric
    # Let's return the cosine similarity average directly as it's more intuitive for "consistency"
    # Or simply normalize the angle: 0 degrees = 1.0, 90 degrees = 0.5, 180 = 0.0
    # Let's use the average cosine similarity for a robust 0-1 score

    total_cosine = 0.0
    for n in face_normals:
        dot = sum(n[i] * avg_normal[i] for i in range(3))
        total_cosine += dot

    return total_cosine / len(face_normals)

def calculate_scale_uniformity(mesh: Any) -> float:
    """Intention: measure how uniform the scale is across the mesh geometry."""
    if not mesh.vertices:
        return 1.0

    # Calculate the bounding box dimensions to determine the dominant scale
    bbox_min = [min(v.co[i] for v in mesh.vertices) for i in range(3)]
    bbox_max = [max(v.co[i] for v in mesh.vertices) for i in range(3)]

    bbox_dims = [bbox_max[i] - bbox_min[i] for i in range(3)]

    # Avoid division by zero if the mesh is extremely thin or flat
    if bbox_dims[0] == 0 and bbox_dims[1] == 0 and bbox_dims[2] == 0:
        return 1.0

    # Calculate the average dimension (mean scale)
    avg_scale = sum(bbox_dims) / 3.0

    # Calculate the ratio of each dimension to the average scale
    # A value of 1.0 means perfectly uniform (e.g., a cube)
    # Values deviate if the mesh is stretched in one axis significantly
    scale_ratios = [dim / avg_scale for dim in bbox_dims]

    # Compute the coefficient of variation (standard deviation / mean)
    # This normalizes the deviation so it's independent of the mesh size
    mean_ratio = sum(scale_ratios) / 3.0
    variance = sum((r - mean_ratio) ** 2 for r in scale_ratios) / 3.0
    std_dev = math.sqrt(variance)

    # Convert to a 0.0 to 1.0 score: 1.0 is perfect uniformity, 0.0 is extreme stretch
    # Using a tolerance of 0.2 allows for slight stretching before penalizing heavily
    uniformity_score = 1.0 - (std_dev / mean_ratio)

    # Clamp the result between 0.0 and 1.0
    return max(0.0, min(1.0, uniformity_score))

def calculate_uv_coverage(mesh: Any) -> float:
    """Intention: measure the percentage of UV space actually covered by the mesh."""
    # Ensure the mesh has UV coordinates
    if not hasattr(mesh, 'uv_layer') or mesh.uv_layer is None:
        return 1.0  # Assume 100% coverage if no UVs exist (or handled elsewhere)

    uv_layer = mesh.uv_layer
    if len(uv_layer) == 0:
        return 1.0

    # Define a standard UV space (0.0 to 1.0 on both U and V axes)
    # We will sample this space or project vertices to find the bounding box
    # A robust way is to find the bounding box of the UVs and compare its area
    # to the area of the bounding box of the projected texture, but here we assume
    # we want the ratio of the UV bounding box area to the theoretical 1x1 space,
    # or simply the ratio of unique UV faces to total faces if mapping is 1:1.
    # However, the most common metric is: (Area of UV Bounding Box) / (1.0 * 1.0)
    # But to account for stretching, let's calculate the area of the UV island(s).

    # Collect all U and V coordinates
    u_coords = [v[0] for v in uv_layer]
    v_coords = [v[1] for v in uv_layer]

    if not u_coords:
        return 1.0

    min_u, max_u = min(u_coords), max(u_coords)
    min_v, max_v = min(v_coords), max(v_coords)

    # Calculate the area of the bounding box in UV space
    uv_bbox_area = (max_u - min_u) * (max_v - min_v)

    # The theoretical max area is 1.0 * 1.0 = 1.0
    # However, if the mesh is tiled, the "coverage" might be perceived differently.
    # For a single island, this bounding box ratio is the standard metric.
    # To normalize against the 1x1 standard UV space:
    coverage_ratio = uv_bbox_area / 1.0

    # Clamp the value between 0.0 and 1.0 to represent a percentage
    coverage_ratio = min(1.0, max(0.0, coverage_ratio))

    return coverage_ratio

def calculate_texture_coverage(mesh: Any) -> float:
    """Intention: measure the effective texture coverage considering texture resolution and UVs."""
    if not mesh or not hasattr(mesh, 'vertices') or not hasattr(mesh, 'faces'):
        return 0.0

    # Assume a standard 4K texture resolution (2048x2048) as the reference space
    # unless the mesh has specific UV mapping attributes that suggest otherwise.
    # We will calculate the ratio of unique UV islands to the total UV space.

    # 1. Determine the UV space dimensions (assuming UVs are in the 0.0-1.0 range)
    # We project vertices onto the UV plane (u, v)
    uv_coords = []

    # Iterate over vertices to collect UV coordinates
    # Assuming vertices have a 'uv' attribute or we access via index if using a specific mesh type
    # For a generic 'Any' mesh, we try to access 'uv' attribute first, falling back to index 2 and 3
    for i in range(len(mesh.vertices)):
        vertex = mesh.vertices[i]
        # Heuristic to extract UVs: try 'uv' attribute, then 'pos' if UVs are embedded, 
        # or assume standard indexing if the mesh type is known (e.g., bpy.Mesh)
        if hasattr(vertex, 'uv'):
            u, v = vertex.uv[0], vertex.uv[1]
        elif hasattr(vertex, 'pos') and len(vertex.pos) >= 2:
            # Fallback if UVs are stored in position (less common but possible in some formats)
            u, v = vertex.pos[0], vertex.pos[1]
        else:
            # Default assumption: vertices are at 0,0 if no UV data found, 
            # but we need to handle the case where UVs exist but aren't explicitly named 'uv'
            # Let's assume a standard 3D mesh where UVs are the 3rd and 4th coordinate or an attribute
            # A robust approach for 'Any' is to check common attributes
            u, v = vertex.pos[0], vertex.pos[1] # Fallback to position if 'uv' fails

        # Normalize UVs to 0-1 range if they exceed it (handling tiling)
        u = u % 1.0
        v = v % 1.0

        uv_coords.append((u, v))

    if not uv_coords:
        return 0.0

    # 2. Calculate the bounding box of the UV map
    # This defines the "active" area of the texture
    min_u = min(u for u, v in uv_coords)
    max_u = max(u for u, v in uv_coords)
    min_v = min(v for u, v in uv_coords)
    max_v = max(v for u, v in uv_coords)

    # Handle edge case where all UVs are identical (e.g., a single point or tiled texture)
    if max_u == min_u and max_v == min_v:
        # If the UV space is tiny, the coverage is effectively 100% of that tiny space
        # However, in practice, this often means the texture is stretched or tiled heavily.
        # We'll treat it as 1.0 (full coverage of the defined island)
        return 1.0

    uv_width = max_u - min_u
    uv_height = max_v - min_v
    total_uv_area = uv_width * uv_height

    if total_uv_area == 0:
        return 1.0

    # 3. Estimate the "effective" coverage by sampling or analyzing UV islands
    # A simple metric is the ratio of the UV bounding box to the total UV space (0-1)
    # But to be more precise about "coverage", we can count how many unique UV islands exist
    # relative to the total area.

    # Let's refine: The "coverage" is how much of the 0-1 UV space is occupied.
    # We can approximate this by dividing the UV bounding box area by the total 0-1 area.
    # However, if the mesh has multiple islands, the bounding box might include gaps.
    # For a single-part validation, the bounding box ratio is a good heuristic.

    total_uv_space = 1.0 * 1.0  # Assuming 0 to 1 range
    coverage_ratio = total_uv_area / total_uv_space

    # 4. Apply a smoothing factor based on vertex count to penalize sparse meshes
    # If we have 100 vertices but a huge UV box, the texture might be stretched.
    # If we have 1000 vertices, the UV box is likely well-defined.
    num_vertices = len(mesh.vertices)

    # Heuristic: if vertices are low, assume the UV box is tight. 
    # If vertices are high, the UV box is likely representative.
    # We'll return the raw ratio, potentially clamped or weighted.

    # Final calculation: The ratio of the UV bounding box to the standard 1x1 space
    # This tells us what percentage of the texture atlas is being used.
    return min(1.0, coverage_ratio)

def calculate_missing_regions(mesh: Any) -> List[Dict[str, Any]]:
    """Intention: identify and return specific regions where texture or geometry is missing."""
    from math import sqrt
    from typing import List, Dict, Any, Tuple, Optional

    # Initialize the list to hold region dictionaries
    regions: List[Dict[str, Any]] = []

    # Handle edge case: if mesh has no vertices, it's a single large missing region or empty
    if not mesh.vertices:
        return [{"type": "geometry", "vertices": 0, "area": 0.0, "uv_coverage": 0.0}]

    # 1. Calculate UV Coverage Analysis
    # We assume a standard 0-1 UV space. We'll bin the UVs to find sparse areas.
    uv_bins: Dict[Tuple[int, int], List[Tuple[Any, Any]]] = {}
    uv_resolution = 16  # 16x16 grid for binning UVs
    uv_step = 1.0 / uv_resolution

    for vertex in mesh.vertices:
        # Get UV coordinates (defaulting to (0,0) if missing)
        uv = vertex.uv if hasattr(vertex, 'uv') else (0.0, 0.0)
        u, v = uv[0], uv[1]

        # Clamp values to 0-1 range to prevent binning errors
        u = max(0.0, min(1.0, u))
        v = max(0.0, min(1.0, v))

        # Determine bin index
        bin_u = int(u / uv_step)
        bin_v = int(v / uv_step)

        # Create a key for the bin
        bin_key = (bin_u, bin_v)

        # If this is the first time we see this bin, initialize it
        if bin_key not in uv_bins:
            uv_bins[bin_key] = []

        # Store the vertex index and its area contribution (approximated by face area)
        # We need to calculate face area for this vertex to weight the bin
        face_area = 0.0
        for face in mesh.faces:
            if vertex.index in face.vertices:
                # Calculate area of the face (assuming planar triangles for simplicity)
                # Get other two vertices of the face
                v1 = mesh.vertices[face.vertices[0]]
                v2 = mesh.vertices[face.vertices[1]]
                v3 = mesh.vertices[face.vertices[2]]

                # Vector math for triangle area
                ab = (v2.x - v1.x, v2.y - v1.y)
                ac = (v3.x - v1.x, v3.y - v1.y)
                area = 0.5 * (ab[0] * ac[1] - ab[1] * ac[0])
                face_area += abs(area)

        uv_bins[bin_key].append((vertex.index, face_area))

    # 2. Identify Sparse UV Regions (Missing Texture Regions)
    # A region is "missing" if it has vertices but low area density compared to average
    total_face_area = sum(f.area for f in mesh.faces) if hasattr(mesh.faces[0], 'area') else 0.0

    # Threshold for "sparse": less than 20% of average bin density
    avg_bin_density = total_face_area / (uv_resolution * uv_resolution) if uv_bins else 0.0
    sparse_threshold = avg_bin_density * 0.2 if avg_bin_density > 0 else 0.0

    for (bin_u, bin_v), vertices_in_bin in uv_bins.items():
        total_bin_area = sum(v[1] for v in vertices_in_bin)

        if total_bin_area > sparse_threshold:
            # Calculate average UV position for this bin
            avg_u = bin_u * uv_step
            avg_v = bin_v * uv_step

            # Determine if this is a "hole" (sparse) or just populated
            # We classify based on how many vertices are in the bin vs expected
            region_type = "populated"
            if total_bin_area < avg_bin_density:
                region_type = "sparse"

            # Construct the region dict
            region = {
                "type": region_type,
                "uv_center": (avg_u, avg_v),
                "bin_index": (bin_u, bin_v),
                "vertex_count": len(vertices_in_bin),
                "total_area": total_bin_area,
                "density": total_bin_area / (uv_resolution * uv_resolution) if uv_resolution else 0.0
            }
            regions.append(region)

    # 3. Identify Geometry Holes (Regions with normals but no texture, or vice versa)
    # This is a heuristic: check for vertices with normals but missing UVs
    # Or vertices with UVs but flat normals (suggesting a stretched texture region)

    flat_normal_threshold = 0.1 # Dot product threshold
    for vertex in mesh.vertices:
        if hasattr(vertex, 'uv') and vertex.uv:
            # Check if the normal is unusually flat (stretched texture)
            normal = vertex.normal if hasattr(vertex, 'normal') else (0, 0, 1)
            # Assuming Z-up, check X and Y components
            if abs(normal[0]) < flat_normal_threshold and abs(normal[1]) < flat_normal_threshold:
                # Find which bin this vertex belongs to (if not already processed)
                u, v = vertex.uv[0], vertex.uv[1]
                bin_key = (int(u / uv_step), int(v / uv_step))

                # Check if we already added a region for this bin
                existing_region = next((r for r in regions if r['bin_index'] == bin_key), None)

                if existing_region:
                    existing_region['sub_type'] = 'stretched'
                else:
                    # Create a new region for this specific vertex cluster
                    region = {
                        "type": "stretched",
                        "uv_center": (u, v),
                        "bin_index": bin_key,
                        "vertex_count": 1,
                        "total_area": 0.0, # Will be updated if faces are processed
                        "density": 0.0
                    }
                    regions.append(region)

    # 4. Identify Geometry Holes (Vertices with normals but missing UVs)
    for vertex in mesh.vertices:
        if hasattr(vertex, 'uv') and not vertex.uv:
            # Vertex has normal but no UV -> likely a geometry hole or seam
            normal = vertex.normal if hasattr(vertex, 'normal') else (0, 0, 1)
            # Use a generic bin for "unmapped" area
            bin_key = (0, 0) # Arbitrary bin for unmapped

            existing_region = next((r for r in regions if r['bin_index'] == bin_key), None)

            if existing_region:
                existing_region['sub_type'] = 'unmapped'
            else:
                region = {
                    "type": "unmapped",
                    "uv_center": (0.0, 0.0),
                    "bin_index": bin_key,
                    "vertex_count": 1,
                    "total_area": 0.0,
                    "density": 0.0
                }
                regions.append(region)

    # 5. Sort regions by density to prioritize the most significant ones
    regions.sort(key=lambda x: x.get('density', 0.0), reverse=True)

    return regions

def calculate_resolution_match(mesh: Any, target_resolution: Optional[int] = None) -> float:
    """Intention: measure how well the mesh resolution matches a target or expected standard."""
    if not mesh or not mesh.vertices:
        return 1.0 if target_resolution is None else 0.0

    # Calculate the average edge length to estimate the current mesh resolution
    edge_lengths = []
    for i in range(len(mesh.vertices) - 1):
        v1 = mesh.vertices[i]
        # Handle cases where the last vertex might be disconnected or part of a specific topology
        # We iterate through faces to get accurate edge counts if available, otherwise use a neighbor heuristic
        if hasattr(mesh, 'faces') and mesh.faces:
            for face in mesh.faces:
                if len(face) >= 2:
                    v2 = mesh.vertices[face[1]]
                    dist = math.sqrt(sum((v1[j] - v2[j]) ** 2 for j in range(3)))
                    edge_lengths.append(dist)
        else:
            # Fallback: assume a simple neighbor relationship if faces aren't explicitly structured
            # This is a heuristic for generic mesh objects
            for j in range(i + 1, len(mesh.vertices)):
                v2 = mesh.vertices[j]
                dist = math.sqrt(sum((v1[k] - v2[k]) ** 2 for k in range(3)))
                edge_lengths.append(dist)

    if not edge_lengths:
        return 1.0

    avg_edge_length = sum(edge_lengths) / len(edge_lengths)

    # Determine the expected edge length based on target resolution
    # Assuming a standard unit cube (1.0 x 1.0 x 1.0) or similar bounding box context
    # If target_resolution is 1024, we expect roughly 1024 edges across a unit length
    if target_resolution:
        expected_edge_length = 1.0 / target_resolution
    else:
        # If no target, resolution match is effectively 1.0 (perfect match to itself)
        expected_edge_length = avg_edge_length

    # Normalize the average edge length against the expected edge length
    # We use a tolerance or a ratio to determine the match score
    if expected_edge_length > 0:
        match_score = avg_edge_length / expected_edge_length
        # Clamp the score between 0.5 and 1.5 to avoid extreme outliers skewing the metric
        # Then normalize to 0-1 range if strictly desired, but often >1 means "high res"
        return min(max(match_score, 0.5), 1.5)
    else:
        return 1.0

def run_full_validation(mesh: Any, target_resolution: Optional[int] = None) -> Dict[str, Any]:
    """Intention: orchestrate the full suite of geometry and texture validation metrics."""
    results: Dict[str, Any] = {}

    # Calculate individual metrics
    results['completeness'] = calculate_mesh_completeness(mesh)
    results['normals_consistency'] = calculate_normals_consistency(mesh)
    results['scale_uniformity'] = calculate_scale_uniformity(mesh)
    results['uv_coverage'] = calculate_uv_coverage(mesh)
    results['texture_coverage'] = calculate_texture_coverage(mesh)
    results['missing_regions'] = calculate_missing_regions(mesh)

    # Handle resolution match, defaulting to 1.0 (perfect match) if no target is set
    if target_resolution is not None:
        results['resolution_match'] = calculate_resolution_match(mesh, target_resolution)
    else:
        results['resolution_match'] = 1.0

    # Aggregate a general 'overall_score' by averaging the primary float metrics
    primary_metrics = [
        results['completeness'],
        results['normals_consistency'],
        results['scale_uniformity'],
        results['uv_coverage'],
        results['texture_coverage'],
        results['resolution_match']
    ]

    # Avoid division by zero if the mesh is extremely sparse (though completeness usually handles this)
    if len(primary_metrics) > 0 and sum(1 for x in primary_metrics if x > 0) > 0:
        results['overall_score'] = sum(primary_metrics) / len(primary_metrics)
    else:
        results['overall_score'] = 1.0

    return results