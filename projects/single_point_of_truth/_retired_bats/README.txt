RETIRED ENTRY POINTS — kept, not deleted (project rule: dehydrate, never delete)

DEEP.bat  retired 2026-07-25. RUN_SPOT.bat now runs the same deep round-robin
          (spot.deep.run_deep) with the live GUI on top, and forwards the same
          flags, so this file had no capability of its own left:
              RUN_SPOT.bat --hours 24 --models 1:1,4:2
          spot/deep.py is unchanged and still runnable headless:
              py -3.11 -m spot.deep --hours 24
