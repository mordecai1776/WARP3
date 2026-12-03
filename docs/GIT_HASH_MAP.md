# Git commit hash map — 2026-12-02 history rewrite

On 2026-12-02 `projects/data/` (the CIFAR-10 dataset, including a 163 MB archive over GitHub's 100 MB limit) was removed from every commit so the repo could be pushed to GitHub. Nothing else changed in any commit's tree, message, author or date. Commits from `326962a` onward got new hashes; earlier commits kept theirs.

Docs written before this date cite the OLD hashes and are left verbatim. Resolve a cited hash with this table. The pre-rewrite repository is preserved in full at `APEX/WARP3_pre_rewrite_2026-12-02.bundle` (`git clone <bundle>` restores it).

| Old | New | Subject |
|---|---|---|
| `326962aefbe7693196def248fcd4a735d2285231` | `c8866072b73e547c706407eae0f89f5179e17428` | WARP2: all work since 2026-11-01, through BUILD_LOG 1531 |
| `4f47ee4cce3107be85f85bd24683f2abcd0e2410` | `45df4455ec0e58caafa6931cb72370e2cb369de7` | Eye pairs held small as tags: tensor book, each distinct tensor kept once (BUILD_LOG 1535, 1537) |
| `2e13c47f2dded2b07e5fc7e5cfb03794d5cb594c` | `e25df920ad41aaa21266963bb3622d3ae8661896` | Tensor book: no-dimension tensors keep their shape; index read once (BUILD_LOG 1537, 1539) |
| `5246de6610dc689b8d0c63805d1bd87c8185b055` | `a86a18cc30cd84468be13beec8bf6110de0a2df5` | Eye reads its pairs from the tensor book; the mould is used at all (BUILD_LOG 1546, 1547) |
| `e174b367054bdc0bc72d13dd9822d939221bc5c4` | `ff8d9b53614cbae91a2f6385abb25f66eade605e` | Nothing is kept for a program that is not running now; his words of 2026-11-11 evening in the design (BUILD_LOG 1548) |
| `5d18c43e260da0506df6cd43d6a98cdebd48b177` | `2765d4b6eff9df887d1831fe05f1845c7b07f7e1` | His words of 2026-11-11 21:31-22:01 in the design file (BUILD_LOG 1550) |
| `c35e6041645e389a35794128357eb64529cd65a8` | `d7066ebe5abd907d306ab13112ca671e94b5ad21` | His words of 2026-11-11 22:09-22:48 in the design file (BUILD_LOG 1552) |
| `962b9371ac9cea4014a120d24a22d4480218d6e2` | `bd73efbe832b4853437784fb135b38e80cfca13e` | The graph and every internal model working from the small form (BUILD_LOG 1562-1572, 2026-11-12) |
| `d25378c4fd361755d341a51f7b7f59cf53e82d17` | `8b8d2f44090f81151b931b4bea5d2f24df47a7a8` | The Eye's save takes its memory a piece at a time; everything from the night of 2026-11-11 written in full (BUILD_LOG 1574-1575, 2026-11-12) |
| `21dc861a12591562d2c4320a2666b610531fe7b7` | `a0cb349737676368c4aa0346141fdde831851487` | Restore full dehydrated-tag working scope from supplied conversation |
| `2e7d2a16ae292d01348019111270eeef53208802` | `84738a0391073f02460b1cc2033500db70748ecf` | BUILD_LOG 1578: RAM adaptation, dehydrated KG working representation, and dehydrated model/adapter execution |
| `42f4c8424bf36d3d7ff8c391d3ba4feeaad9de64` | `eaadd78a9e4fdec6c533f717064436de3dff671c` | Build 1580: End-to-end dehydrated KG tag mechanisms, web-tag design search, and slice wiring |
| `71ae2cd34ea450ed3498c82ee534ac1138c60420` | `83dff76291e6741160dae76b7fe5a83603d37ccf` | Build 1581-1582: Models and media/datasets in smaller dehydrated tag forms everywhere |
