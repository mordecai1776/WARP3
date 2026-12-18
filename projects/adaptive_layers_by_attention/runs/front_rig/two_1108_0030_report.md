# The wall: two_1108_0030

CIFAR-10 test accuracy (%) under each circumstance, mean ± sd over repeats. size32 is the trained size; size24/size48 are the same pictures shown smaller/bigger; quarter_turn, turn15 and shift are the test pictures turned or shifted.

| amount | grid | fixed | reader | params | n | size32 | size24 | size48 | quarter_turn | turn15 | shift |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | both | none | conv | 586110 | 3 | 84.9 ± 0.3 | 79.4 ± 0.3 | 53.1 ± 2.2 | 36.1 ± 0.5 | 73.7 ± 0.3 | 58.5 ± 0.7 |
| all | both(found centre) | none | conv | 588912 | 3 | 85.1 ± 0.4 | 79.4 ± 0.3 | 53.6 ± 2.4 | 36.9 ± 0.7 | 74.3 ± 0.9 | 57.7 ± 0.3 |
| all | circles(found centre) | none | conv | 297596 | 3 | 72.9 ± 0.6 | 67.2 ± 0.7 | 71.9 ± 0.5 | 71.6 ± 0.4 | 70.3 ± 0.2 | 31.4 ± 1.3 |
| all | pixels | none | conv | 647386 | 3 | 86.1 ± 0.4 | 80.8 ± 0.3 | 46.9 ± 1.2 | 33.0 ± 1.3 | 75.3 ± 0.3 | 64.2 ± 0.1 |
| 1000 | both | none | conv | 586110 | 3 | 74.7 ± 0.5 | 69.9 ± 0.3 | 44.4 ± 3.1 | 30.9 ± 0.9 | 64.0 ± 0.9 | 49.3 ± 0.4 |
| 1000 | both(found centre) | none | conv | 588912 | 3 | 74.9 ± 0.4 | 70.1 ± 0.5 | 44.9 ± 1.6 | 31.2 ± 0.6 | 63.8 ± 0.7 | 49.2 ± 1.6 |
| 1000 | circles(found centre) | none | conv | 297596 | 3 | 61.8 ± 0.9 | 58.0 ± 0.1 | 61.5 ± 0.7 | 61.0 ± 1.0 | 60.2 ± 0.4 | 29.3 ± 0.9 |
| 1000 | pixels | none | conv | 647386 | 3 | 75.5 ± 0.1 | 70.1 ± 0.2 | 40.9 ± 0.0 | 27.4 ± 0.8 | 63.9 ± 0.7 | 54.5 ± 0.7 |
| 500 | both | none | conv | 586110 | 3 | 68.2 ± 0.2 | 64.7 ± 0.2 | 41.5 ± 2.1 | 29.8 ± 0.3 | 59.4 ± 1.3 | 44.5 ± 0.5 |
| 500 | both(found centre) | none | conv | 588912 | 3 | 67.9 ± 0.3 | 64.8 ± 0.5 | 40.9 ± 1.9 | 29.9 ± 0.3 | 58.7 ± 1.8 | 44.0 ± 1.7 |
| 500 | circles(found centre) | none | conv | 297596 | 3 | 54.9 ± 0.3 | 52.1 ± 0.5 | 54.5 ± 0.0 | 53.9 ± 0.7 | 53.7 ± 0.2 | 27.6 ± 0.9 |
| 500 | pixels | none | conv | 647386 | 3 | 67.8 ± 0.7 | 64.0 ± 0.7 | 35.8 ± 0.8 | 25.3 ± 0.2 | 57.8 ± 1.3 | 48.8 ± 1.0 |
| 100 | both | none | conv | 586110 | 3 | 50.5 ± 0.4 | 48.9 ± 0.4 | 39.5 ± 2.0 | 29.5 ± 0.8 | 46.0 ± 1.2 | 34.7 ± 0.6 |
| 100 | both(found centre) | none | conv | 588912 | 3 | 50.2 ± 1.0 | 48.3 ± 1.6 | 40.2 ± 1.4 | 28.0 ± 0.4 | 45.7 ± 1.2 | 33.9 ± 1.3 |
| 100 | circles(found centre) | none | conv | 297596 | 3 | 41.2 ± 0.1 | 39.4 ± 0.4 | 40.7 ± 0.2 | 40.7 ± 0.4 | 40.3 ± 0.2 | 25.3 ± 0.6 |
| 100 | pixels | none | conv | 647386 | 3 | 50.4 ± 0.3 | 47.7 ± 0.4 | 32.6 ± 2.9 | 23.2 ± 1.2 | 44.7 ± 1.2 | 39.3 ± 1.8 |

## What sticks (top combination per circumstance)

all data:
  size32: pixels+none+conv 86.1 ± 0.4; plain pixels+conv 86.1, lead +0.0
  size24: pixels+none+conv 80.8 ± 0.3; plain pixels+conv 80.8, lead +0.0
  size48: circles(found centre)+none+conv 71.9 ± 0.5; plain pixels+conv 46.9, lead +25.0
  quarter_turn: circles(found centre)+none+conv 71.6 ± 0.4; plain pixels+conv 33.0, lead +38.6
  turn15: pixels+none+conv 75.3 ± 0.3; plain pixels+conv 75.3, lead +0.0
  shift: pixels+none+conv 64.2 ± 0.1; plain pixels+conv 64.2, lead +0.0

1000 per class:
  size32: pixels+none+conv 75.5 ± 0.1; plain pixels+conv 75.5, lead +0.0
  size24: both(found centre)+none+conv 70.1 ± 0.5; plain pixels+conv 70.1, lead +0.0
  size48: circles(found centre)+none+conv 61.5 ± 0.7; plain pixels+conv 40.9, lead +20.6
  quarter_turn: circles(found centre)+none+conv 61.0 ± 1.0; plain pixels+conv 27.4, lead +33.6
  turn15: both+none+conv 64.0 ± 0.9; plain pixels+conv 63.9, lead +0.1
  shift: pixels+none+conv 54.5 ± 0.7; plain pixels+conv 54.5, lead +0.0

500 per class:
  size32: both+none+conv 68.2 ± 0.2; plain pixels+conv 67.8, lead +0.4
  size24: both(found centre)+none+conv 64.8 ± 0.5; plain pixels+conv 64.0, lead +0.8
  size48: circles(found centre)+none+conv 54.5 ± 0.0; plain pixels+conv 35.8, lead +18.7
  quarter_turn: circles(found centre)+none+conv 53.9 ± 0.7; plain pixels+conv 25.3, lead +28.6
  turn15: both+none+conv 59.4 ± 1.3; plain pixels+conv 57.8, lead +1.7
  shift: pixels+none+conv 48.8 ± 1.0; plain pixels+conv 48.8, lead +0.0

100 per class:
  size32: both+none+conv 50.5 ± 0.4; plain pixels+conv 50.4, lead +0.1
  size24: both+none+conv 48.9 ± 0.4; plain pixels+conv 47.7, lead +1.2
  size48: circles(found centre)+none+conv 40.7 ± 0.2; plain pixels+conv 32.6, lead +8.1
  quarter_turn: circles(found centre)+none+conv 40.7 ± 0.4; plain pixels+conv 23.2, lead +17.6
  turn15: both+none+conv 46.0 ± 1.2; plain pixels+conv 44.7, lead +1.3
  shift: pixels+none+conv 39.3 ± 1.8; plain pixels+conv 39.3, lead +0.0
