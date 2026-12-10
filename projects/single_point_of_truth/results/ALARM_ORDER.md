# False alarms of the cube network - grouped, broken down, in order

Taught figure's make-up: {'dimension': 3, 'corners': 8, 'edges': 12, 'curved': False, 'outline': 6}
Rows read: 114

| order | group | first fires at pictures | strongest then | mean alarm | each member shares with the taught figure |
|---|---|---|---|---|---|
| 1 | circle, polygon6 | 2 | 0.963 | 0.424 | circle: nothing; polygon6: outline 6 |
| 2 | triangle | 2 | 0.709 | -0.059 | triangle: only being straight-edged |
| 3 | polygon5 | 2 | 0.425 | -0.263 | polygon5: only being straight-edged |
| 4 | hypercube4 | 2 | 0.228 | -0.155 | hypercube4: only being straight-edged |
| 5 | octahedron | 2 | 0.198 | -0.086 | octahedron: dimension 3, edges 12 |
| 6 | sphere | 2 | 0.195 | -0.268 | sphere: dimension 3 |
| 7 | dodecahedron | 2 | 0.059 | -0.171 | dodecahedron: dimension 3 |
| 8 | cross4, polygon4 | 2 | 0.035 | -0.354 | cross4: corners 8, outline 6; polygon4: only being straight-edged |
| 9 | tetrahedron | 4 | 0.815 | -0.281 | tetrahedron: dimension 3 |
| 10 | icosahedron | 4 | 0.660 | -0.305 | icosahedron: dimension 3, outline 6 |
| 11 | segment | 4 | 0.265 | -0.327 | segment: only being straight-edged |
| 12 | cell24, simplex4 | 4 | 0.089 | -0.296 | cell24: only being straight-edged; simplex4: only being straight-edged |
| 13 | polygon8 | 4 | 0.069 | -0.296 | polygon8: corners 8 |

## Each figure's make-up

- cell24: {'dimension': 4, 'corners': 24, 'edges': 96, 'curved': False, 'outline': 8}
- circle: {'dimension': 2, 'corners': 64, 'edges': 64, 'curved': True, 'outline': 'round'}
- cross4: {'dimension': 4, 'corners': 8, 'edges': 24, 'curved': False, 'outline': 6}
- dodecahedron: {'dimension': 3, 'corners': 20, 'edges': 30, 'curved': False, 'outline': 10}
- hypercube4: {'dimension': 4, 'corners': 16, 'edges': 32, 'curved': False, 'outline': 8}
- icosahedron: {'dimension': 3, 'corners': 12, 'edges': 30, 'curved': False, 'outline': 6}
- octahedron: {'dimension': 3, 'corners': 6, 'edges': 12, 'curved': False, 'outline': 4}
- polygon4: {'dimension': 2, 'corners': 4, 'edges': 4, 'curved': False, 'outline': 4}
- polygon5: {'dimension': 2, 'corners': 5, 'edges': 5, 'curved': False, 'outline': 5}
- polygon6: {'dimension': 2, 'corners': 6, 'edges': 6, 'curved': False, 'outline': 6}
- polygon8: {'dimension': 2, 'corners': 8, 'edges': 8, 'curved': False, 'outline': 8}
- segment: {'dimension': 1, 'corners': 2, 'edges': 1, 'curved': False, 'outline': 2}
- simplex4: {'dimension': 4, 'corners': 5, 'edges': 10, 'curved': False, 'outline': 4}
- sphere: {'dimension': 3, 'corners': 192, 'edges': 192, 'curved': True, 'outline': 'round'}
- tetrahedron: {'dimension': 3, 'corners': 4, 'edges': 6, 'curved': False, 'outline': 4}
- triangle: {'dimension': 2, 'corners': 3, 'edges': 3, 'curved': False, 'outline': 3}

## Candidate concepts of the taught figure, from what it is mistaken for

- cube: curved False (groups [1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13])
- cube: outline 6 (groups [1, 8, 10])
- cube: dimension 3 (groups [5, 6, 7, 9, 10])
- cube: edges 12 (groups [5])
- cube: corners 8 (groups [8, 13])
