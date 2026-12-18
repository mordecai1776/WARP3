# The wall: wall_1108_1700

CIFAR-10 test accuracy (%) under each circumstance, mean ± sd over repeats. size32 is the trained size; size24/size48 are the same pictures shown smaller/bigger; quarter_turn, turn15 and shift are the test pictures turned or shifted.

| amount | grid | fixed | reader | params | n | size32 | size24 | size48 | quarter_turn | turn15 | shift |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | circles | none | conv | 294794 | 3 | 72.8 ± 0.4 | 66.3 ± 0.4 | 71.8 ± 0.2 | 72.8 ± 0.5 | 69.8 ± 0.4 | 32.4 ± 0.7 |
| all | circles | none | flex | 303494 | 3 | 66.8 ± 1.0 | 63.8 ± 1.1 | 66.2 ± 0.9 | 66.7 ± 1.1 | 65.3 ± 0.3 | 32.6 ± 0.4 |
| all | circles | none | rotated | 294794 | 3 | 71.3 ± 0.4 | 65.7 ± 1.3 | 70.4 ± 0.5 | 71.2 ± 0.4 | 68.6 ± 1.1 | 32.8 ± 0.6 |
| all | circles | random | conv | 306314 | 3 | 70.7 ± 0.3 | 65.6 ± 0.6 | 70.0 ± 0.1 | 70.7 ± 0.1 | 68.3 ± 0.4 | 30.6 ± 0.1 |
| all | circles | random | flex | 315014 | 3 | 66.1 ± 0.3 | 62.0 ± 1.0 | 65.4 ± 0.4 | 66.0 ± 0.4 | 63.6 ± 0.4 | 29.6 ± 0.3 |
| all | circles | random | rotated | 306314 | 3 | 69.1 ± 0.1 | 64.8 ± 0.4 | 68.4 ± 0.3 | 69.0 ± 0.1 | 67.0 ± 0.4 | 29.9 ± 1.0 |
| all | circles | scattering | conv | 377738 | 3 | 68.7 ± 0.8 | 64.4 ± 1.5 | 68.0 ± 0.8 | 62.0 ± 0.7 | 63.9 ± 1.1 | 28.9 ± 1.1 |
| all | circles | scattering | flex | 386438 | 3 | 67.3 ± 0.4 | 63.1 ± 1.6 | 66.7 ± 0.7 | 64.5 ± 0.6 | 64.1 ± 1.1 | 29.9 ± 1.1 |
| all | circles | scattering | rotated | 377738 | 3 | 69.3 ± 0.4 | 64.8 ± 1.0 | 68.5 ± 0.5 | 63.7 ± 0.3 | 64.6 ± 0.6 | 30.5 ± 0.7 |
| all | pixels | none | conv | 288746 | 3 | 83.9 ± 0.3 | 77.9 ± 0.2 | 45.1 ± 2.4 | 30.3 ± 1.5 | 72.5 ± 1.6 | 59.3 ± 1.4 |
| all | pixels | none | flex | 297446 | 3 | 79.6 ± 0.4 | 16.4 ± 1.5 | 23.6 ± 3.7 | 28.1 ± 0.8 | 71.4 ± 0.6 | 56.3 ± 0.9 |
| all | pixels | none | rotated | 288746 | 3 | 83.0 ± 0.4 | 76.9 ± 0.6 | 43.4 ± 3.2 | 32.0 ± 0.9 | 70.9 ± 0.5 | 58.1 ± 0.4 |
| all | pixels | random | conv | 306314 | 3 | 82.8 ± 0.4 | 76.4 ± 0.3 | 48.3 ± 4.9 | 29.2 ± 1.1 | 71.5 ± 0.6 | 56.5 ± 1.1 |
| all | pixels | random | flex | 315014 | 3 | 77.7 ± 0.7 | 27.9 ± 7.9 | 18.3 ± 4.8 | 27.3 ± 0.7 | 68.5 ± 0.5 | 51.7 ± 0.2 |
| all | pixels | random | rotated | 306314 | 3 | 81.2 ± 0.0 | 74.9 ± 0.5 | 47.3 ± 1.2 | 28.4 ± 0.7 | 70.7 ± 0.6 | 54.6 ± 1.5 |
| all | pixels | scattering | conv | 299114 | 3 | 79.4 ± 0.4 | 71.2 ± 0.4 | 48.7 ± 2.4 | 27.7 ± 0.6 | 69.2 ± 1.1 | 38.4 ± 0.3 |
| all | pixels | scattering | flex | 307814 | 3 | 78.0 ± 0.3 | 69.9 ± 0.3 | 19.2 ± 4.4 | 30.0 ± 0.7 | 68.1 ± 0.6 | 39.2 ± 1.0 |
| all | pixels | scattering | rotated | 299114 | 3 | 79.9 ± 0.5 | 71.3 ± 0.5 | 45.0 ± 1.2 | 29.0 ± 1.5 | 68.9 ± 0.9 | 38.4 ± 0.4 |
| 1000 | circles | none | conv | 294794 | 3 | 61.8 ± 0.2 | 57.2 ± 1.0 | 60.9 ± 0.2 | 61.7 ± 0.2 | 59.6 ± 0.4 | 29.7 ± 0.4 |
| 1000 | circles | none | flex | 303494 | 3 | 53.5 ± 1.3 | 51.5 ± 0.9 | 53.2 ± 1.1 | 53.5 ± 1.3 | 52.5 ± 1.0 | 28.5 ± 1.3 |
| 1000 | circles | none | rotated | 294794 | 3 | 59.5 ± 0.3 | 55.5 ± 0.6 | 58.8 ± 0.1 | 59.4 ± 0.4 | 57.6 ± 0.5 | 30.2 ± 1.0 |
| 1000 | circles | random | conv | 306314 | 3 | 58.6 ± 0.1 | 55.8 ± 0.3 | 58.2 ± 0.2 | 58.6 ± 0.0 | 57.2 ± 0.4 | 28.1 ± 0.8 |
| 1000 | circles | random | flex | 315014 | 3 | 55.8 ± 0.7 | 53.1 ± 1.0 | 55.3 ± 0.7 | 55.7 ± 0.7 | 54.6 ± 0.9 | 27.2 ± 1.0 |
| 1000 | circles | random | rotated | 306314 | 3 | 57.7 ± 1.0 | 54.5 ± 1.2 | 57.2 ± 0.9 | 57.7 ± 1.0 | 56.1 ± 1.2 | 27.0 ± 0.9 |
| 1000 | circles | scattering | conv | 377738 | 3 | 57.6 ± 0.5 | 54.0 ± 0.8 | 56.9 ± 0.8 | 56.2 ± 0.5 | 55.4 ± 0.6 | 25.1 ± 0.4 |
| 1000 | circles | scattering | flex | 386438 | 3 | 54.4 ± 1.0 | 50.3 ± 0.8 | 53.6 ± 1.1 | 54.2 ± 1.2 | 52.3 ± 0.9 | 26.4 ± 0.5 |
| 1000 | circles | scattering | rotated | 377738 | 3 | 57.6 ± 0.5 | 53.2 ± 0.9 | 56.8 ± 0.7 | 56.8 ± 0.4 | 55.3 ± 0.6 | 25.4 ± 0.3 |
| 1000 | pixels | none | conv | 288746 | 3 | 73.4 ± 0.3 | 68.3 ± 0.5 | 39.1 ± 2.9 | 26.1 ± 1.1 | 62.7 ± 0.4 | 52.6 ± 1.5 |
| 1000 | pixels | none | flex | 297446 | 3 | 65.1 ± 1.0 | 23.4 ± 1.9 | 12.7 ± 2.7 | 23.7 ± 1.3 | 60.7 ± 0.7 | 45.1 ± 1.0 |
| 1000 | pixels | none | rotated | 288746 | 3 | 71.6 ± 0.3 | 67.1 ± 0.3 | 33.9 ± 2.7 | 28.4 ± 0.4 | 60.6 ± 0.5 | 52.0 ± 0.6 |
| 1000 | pixels | random | conv | 306314 | 3 | 70.8 ± 0.6 | 64.9 ± 0.6 | 43.0 ± 1.7 | 24.5 ± 0.7 | 61.3 ± 1.1 | 48.6 ± 0.6 |
| 1000 | pixels | random | flex | 315014 | 3 | 63.9 ± 0.1 | 17.3 ± 2.3 | 14.1 ± 2.5 | 23.9 ± 0.5 | 57.5 ± 0.8 | 43.1 ± 0.5 |
| 1000 | pixels | random | rotated | 306314 | 3 | 69.3 ± 0.5 | 64.0 ± 0.5 | 40.6 ± 0.8 | 23.9 ± 0.7 | 60.2 ± 0.3 | 47.6 ± 1.0 |
| 1000 | pixels | scattering | conv | 299114 | 3 | 70.4 ± 0.3 | 62.5 ± 0.6 | 41.2 ± 0.8 | 24.8 ± 0.7 | 61.4 ± 0.7 | 33.8 ± 0.3 |
| 1000 | pixels | scattering | flex | 307814 | 3 | 66.9 ± 0.6 | 60.2 ± 0.9 | 33.5 ± 4.2 | 25.4 ± 1.1 | 58.0 ± 0.6 | 35.0 ± 2.5 |
| 1000 | pixels | scattering | rotated | 299114 | 3 | 70.2 ± 0.2 | 62.6 ± 0.5 | 37.5 ± 3.5 | 25.9 ± 1.0 | 59.8 ± 1.5 | 33.9 ± 0.2 |
| 500 | circles | none | conv | 294794 | 3 | 54.0 ± 0.8 | 51.9 ± 1.7 | 53.8 ± 1.0 | 54.0 ± 0.8 | 53.0 ± 1.4 | 28.0 ± 0.9 |
| 500 | circles | none | flex | 303494 | 3 | 48.1 ± 1.2 | 46.8 ± 0.5 | 47.8 ± 0.9 | 48.1 ± 1.2 | 47.6 ± 0.7 | 27.4 ± 1.2 |
| 500 | circles | none | rotated | 294794 | 3 | 52.9 ± 0.5 | 49.5 ± 0.9 | 52.4 ± 0.3 | 52.9 ± 0.5 | 51.3 ± 0.3 | 29.9 ± 1.3 |
| 500 | circles | random | conv | 306314 | 3 | 52.4 ± 0.8 | 50.4 ± 1.0 | 51.9 ± 0.9 | 52.4 ± 0.8 | 51.4 ± 0.9 | 27.4 ± 0.7 |
| 500 | circles | random | flex | 315014 | 3 | 50.5 ± 0.7 | 48.2 ± 0.7 | 49.9 ± 0.7 | 50.4 ± 0.6 | 49.2 ± 0.7 | 27.6 ± 0.8 |
| 500 | circles | random | rotated | 306314 | 3 | 51.5 ± 0.8 | 49.6 ± 0.6 | 51.2 ± 0.9 | 51.5 ± 0.8 | 50.6 ± 0.7 | 27.8 ± 0.9 |
| 500 | circles | scattering | conv | 377738 | 3 | 51.9 ± 0.5 | 48.4 ± 0.8 | 51.5 ± 0.4 | 51.6 ± 0.8 | 50.3 ± 0.6 | 24.8 ± 1.5 |
| 500 | circles | scattering | flex | 386438 | 3 | 49.6 ± 0.6 | 45.3 ± 1.3 | 49.1 ± 0.8 | 49.6 ± 0.5 | 47.6 ± 1.1 | 25.4 ± 0.5 |
| 500 | circles | scattering | rotated | 377738 | 3 | 52.1 ± 0.2 | 47.9 ± 0.6 | 51.3 ± 0.5 | 51.9 ± 0.4 | 50.2 ± 0.6 | 25.6 ± 0.7 |
| 500 | pixels | none | conv | 288746 | 3 | 67.1 ± 0.2 | 62.9 ± 0.1 | 36.3 ± 1.0 | 25.6 ± 1.0 | 57.1 ± 1.3 | 48.4 ± 1.5 |
| 500 | pixels | none | flex | 297446 | 3 | 55.5 ± 1.5 | 20.4 ± 0.7 | 12.8 ± 0.4 | 21.7 ± 0.4 | 52.9 ± 0.8 | 38.5 ± 2.4 |
| 500 | pixels | none | rotated | 288746 | 3 | 64.7 ± 0.4 | 61.3 ± 0.1 | 31.9 ± 0.9 | 28.8 ± 1.0 | 55.7 ± 1.1 | 48.1 ± 0.7 |
| 500 | pixels | random | conv | 306314 | 3 | 63.1 ± 0.1 | 58.7 ± 0.3 | 38.6 ± 1.4 | 23.7 ± 0.5 | 56.5 ± 0.7 | 43.7 ± 1.0 |
| 500 | pixels | random | flex | 315014 | 3 | 55.7 ± 0.8 | 15.5 ± 1.6 | 11.9 ± 2.0 | 22.5 ± 0.7 | 51.2 ± 1.6 | 38.1 ± 0.5 |
| 500 | pixels | random | rotated | 306314 | 3 | 61.9 ± 0.6 | 58.0 ± 0.4 | 35.5 ± 1.6 | 22.4 ± 1.0 | 53.8 ± 0.5 | 41.5 ± 0.4 |
| 500 | pixels | scattering | conv | 299114 | 3 | 64.0 ± 0.6 | 57.6 ± 0.2 | 36.3 ± 1.3 | 22.5 ± 0.7 | 55.6 ± 0.4 | 32.7 ± 0.8 |
| 500 | pixels | scattering | flex | 307814 | 3 | 60.0 ± 1.1 | 54.8 ± 1.7 | 18.0 ± 3.4 | 24.0 ± 1.2 | 53.0 ± 1.7 | 34.3 ± 2.5 |
| 500 | pixels | scattering | rotated | 299114 | 3 | 64.6 ± 0.6 | 57.8 ± 0.3 | 35.5 ± 1.9 | 25.1 ± 1.2 | 55.2 ± 0.8 | 33.1 ± 0.9 |
| 100 | circles | none | conv | 294794 | 3 | 40.4 ± 0.2 | 39.2 ± 0.5 | 40.1 ± 0.5 | 40.4 ± 0.2 | 39.8 ± 0.5 | 26.5 ± 1.0 |
| 100 | circles | none | flex | 303494 | 3 | 36.9 ± 1.0 | 36.4 ± 1.0 | 36.9 ± 1.0 | 36.9 ± 1.0 | 36.7 ± 1.0 | 26.0 ± 1.0 |
| 100 | circles | none | rotated | 294794 | 3 | 41.0 ± 0.9 | 38.8 ± 0.5 | 40.6 ± 0.7 | 40.9 ± 0.8 | 40.1 ± 0.7 | 27.2 ± 1.2 |
| 100 | circles | random | conv | 306314 | 3 | 38.6 ± 0.3 | 37.6 ± 0.5 | 38.4 ± 0.5 | 38.7 ± 0.3 | 38.2 ± 0.5 | 24.6 ± 1.0 |
| 100 | circles | random | flex | 315014 | 3 | 38.4 ± 0.4 | 37.3 ± 0.7 | 38.1 ± 0.4 | 38.3 ± 0.4 | 37.9 ± 0.3 | 26.1 ± 0.6 |
| 100 | circles | random | rotated | 306314 | 3 | 39.0 ± 0.6 | 37.8 ± 0.3 | 38.8 ± 0.5 | 39.0 ± 0.7 | 38.6 ± 0.4 | 25.2 ± 0.7 |
| 100 | circles | scattering | conv | 377738 | 3 | 37.5 ± 0.6 | 34.7 ± 0.3 | 36.8 ± 0.3 | 37.6 ± 0.6 | 36.1 ± 0.4 | 23.1 ± 0.9 |
| 100 | circles | scattering | flex | 386438 | 3 | 37.1 ± 1.0 | 34.6 ± 1.3 | 36.8 ± 1.1 | 37.2 ± 1.0 | 36.0 ± 1.2 | 25.8 ± 1.6 |
| 100 | circles | scattering | rotated | 377738 | 3 | 37.7 ± 1.3 | 35.4 ± 1.1 | 37.2 ± 1.3 | 37.6 ± 1.3 | 36.5 ± 1.2 | 23.5 ± 0.6 |
| 100 | pixels | none | conv | 288746 | 3 | 50.6 ± 0.6 | 47.7 ± 0.8 | 32.7 ± 2.0 | 23.9 ± 0.5 | 44.3 ± 0.9 | 39.9 ± 2.4 |
| 100 | pixels | none | flex | 297446 | 3 | 37.5 ± 1.4 | 17.1 ± 2.6 | 12.0 ± 1.8 | 22.0 ± 1.2 | 36.7 ± 1.3 | 29.8 ± 1.0 |
| 100 | pixels | none | rotated | 288746 | 3 | 48.3 ± 0.6 | 46.3 ± 0.8 | 30.6 ± 1.8 | 25.2 ± 0.3 | 42.5 ± 0.3 | 37.9 ± 2.2 |
| 100 | pixels | random | conv | 306314 | 3 | 46.7 ± 1.1 | 44.4 ± 0.7 | 33.5 ± 1.8 | 21.3 ± 0.6 | 42.6 ± 2.0 | 35.9 ± 2.1 |
| 100 | pixels | random | flex | 315014 | 3 | 41.8 ± 0.9 | 18.4 ± 2.3 | 14.3 ± 1.7 | 21.5 ± 1.1 | 38.7 ± 0.7 | 34.4 ± 0.9 |
| 100 | pixels | random | rotated | 306314 | 3 | 46.8 ± 1.3 | 44.2 ± 1.2 | 30.5 ± 0.7 | 21.8 ± 0.6 | 42.1 ± 0.8 | 35.0 ± 2.5 |
| 100 | pixels | scattering | conv | 299114 | 3 | 46.7 ± 0.9 | 43.0 ± 0.5 | 30.9 ± 0.6 | 20.3 ± 1.1 | 41.1 ± 1.0 | 30.4 ± 0.8 |
| 100 | pixels | scattering | flex | 307814 | 3 | 44.1 ± 0.4 | 42.2 ± 0.9 | 11.8 ± 1.5 | 24.6 ± 1.4 | 37.9 ± 0.7 | 34.9 ± 2.0 |
| 100 | pixels | scattering | rotated | 299114 | 3 | 46.9 ± 1.6 | 43.5 ± 1.2 | 29.3 ± 2.8 | 21.3 ± 0.9 | 41.4 ± 0.4 | 30.6 ± 0.7 |

## What sticks (top combination per circumstance)

all data:
  size32: pixels+none+conv 83.9 ± 0.3; plain pixels+conv 83.9, lead +0.0
  size24: pixels+none+conv 77.9 ± 0.2; plain pixels+conv 77.9, lead +0.0
  size48: circles+none+conv 71.8 ± 0.2; plain pixels+conv 45.1, lead +26.7
  quarter_turn: circles+none+conv 72.8 ± 0.5; plain pixels+conv 30.3, lead +42.5
  turn15: pixels+none+conv 72.5 ± 1.6; plain pixels+conv 72.5, lead +0.0
  shift: pixels+none+conv 59.3 ± 1.4; plain pixels+conv 59.3, lead +0.0

1000 per class:
  size32: pixels+none+conv 73.4 ± 0.3; plain pixels+conv 73.4, lead +0.0
  size24: pixels+none+conv 68.3 ± 0.5; plain pixels+conv 68.3, lead +0.0
  size48: circles+none+conv 60.9 ± 0.2; plain pixels+conv 39.1, lead +21.8
  quarter_turn: circles+none+conv 61.7 ± 0.2; plain pixels+conv 26.1, lead +35.7
  turn15: pixels+none+conv 62.7 ± 0.4; plain pixels+conv 62.7, lead +0.0
  shift: pixels+none+conv 52.6 ± 1.5; plain pixels+conv 52.6, lead +0.0

500 per class:
  size32: pixels+none+conv 67.1 ± 0.2; plain pixels+conv 67.1, lead +0.0
  size24: pixels+none+conv 62.9 ± 0.1; plain pixels+conv 62.9, lead +0.0
  size48: circles+none+conv 53.8 ± 1.0; plain pixels+conv 36.3, lead +17.4
  quarter_turn: circles+none+conv 54.0 ± 0.8; plain pixels+conv 25.6, lead +28.4
  turn15: pixels+none+conv 57.1 ± 1.3; plain pixels+conv 57.1, lead +0.0
  shift: pixels+none+conv 48.4 ± 1.5; plain pixels+conv 48.4, lead +0.0

100 per class:
  size32: pixels+none+conv 50.6 ± 0.6; plain pixels+conv 50.6, lead +0.0
  size24: pixels+none+conv 47.7 ± 0.8; plain pixels+conv 47.7, lead +0.0
  size48: circles+none+rotated 40.6 ± 0.7; plain pixels+conv 32.7, lead +7.9
  quarter_turn: circles+none+rotated 40.9 ± 0.8; plain pixels+conv 23.9, lead +17.0
  turn15: pixels+none+conv 44.3 ± 0.9; plain pixels+conv 44.3, lead +0.0
  shift: pixels+none+conv 39.9 ± 2.4; plain pixels+conv 39.9, lead +0.0
