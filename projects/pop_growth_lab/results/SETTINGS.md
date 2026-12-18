# Every setting changed alone

Usual runs: 2; they differ from each other by 0.0355 bits. 'times usual' is a variant's change in bits against that.

| setting changed | runs | right | bits | bits per weight | nodes | connections | jumpiness | times usual |
|---|---|---|---|---|---|---|---|---|
| train.optimizer: adamw -> sgd | 2 | -0.479 | +0.8727 | -0.016783 | +2.5 | +3.0 | +0.419 | 24.6 |
| train.learning_rate: 0.0018141715828036726 halved -> 0.0009070857914018363 | 2 | -0.259 | +0.6367 | -0.009692 | -2.0 | -6.0 | -0.042 | 17.9 |
| signals.ema_decay: 0.815752438942486 doubled -> 1.631504877884972 | 2 | -0.258 | +0.6259 | -0.004442 | -4.0 | -8.0 | +0.054 | 17.6 |
| growth_penalty.base_cost: 0.2430715368474504 doubled -> 0.4861430736949008 | 2 | -0.254 | +0.6167 | -0.007940 | -2.5 | -6.0 | +0.013 | 17.4 |
| data.image_size: 32 doubled -> 64 | 2 | -0.253 | +0.6102 | -0.008848 | -1.5 | -3.0 | -0.004 | 17.2 |
| signals.push_weight: 2.5875168323585327 halved -> 1.2937584161792663 | 2 | -0.246 | +0.6064 | -0.003468 | -4.0 | -8.0 | +0.029 | 17.1 |
| factor_adaptation.learning_rate: 0.03793150008251445 halved -> 0.018965750041257223 | 2 | -0.247 | +0.6056 | -0.005802 | -3.5 | -8.0 | +0.029 | 17.0 |
| factor_adaptation.sensitivities: {'dead_wake_threshold': 0.020784896636065642, 'dead_drop_threshold': 0.7616835992176577, 'target_group_size': 0.44677386690787935, 'min_group_size': 0.7204879940427772, 'max_group_size': 0.592198041257446, 'tightness': 0.4861026613888181, 'attention_weight': 0.7278139995333415, 'max_memberships_per_node': 0.9247594630933594, 'cofire_threshold': 0.6181445825163291, 'merge_threshold': 0.7127945635821744, 'split_threshold': 0.632873589109213, 'level_fanout': 0.8392557750958031, 'push_weight': 0.12158157786087176, 'pull_weight': 0.33968066593757773, 'usage_weight': 0.7657050840083147, 'dead_usage_weight': 0.9206867254405738, 'cofire_weight': 0.1506863608925051, 'signal_attention_weight': 0.5398513688236384, 'novelty_weight': 0.31902500832204816, 'saturation_weight': 0.9541267710315563, 'redundancy_weight': 0.40370431666153594, 'group_size_weight': 0.5656805088248092, 'idle_usage_pull': 0.5855813289714928, 'idle_attention_pull': 0.23457218468548058, 'node_pull_weight': 0.46696843457660864, 'overlap_pull_weight': 0.06266084371091951, 'exclusivity_weight': 0.8094639712520911, 'class_coherence_weight': 0.09305820175347002, 'ema_decay': 0.9244432753398825, 'node_wake_threshold': 0.7816706521467254, 'promote_threshold': 0.5769732456311139, 'node_retire_threshold': 0.6319550545776134, 'demote_threshold': 0.37265680033820914, 'consensus_checks': 0.9184817515235616, 'promote_threshold_level_decay': 0.9485011713255836, 'idle_pull_min_group_size': 0.5148142794363082, 'base_cost': 0.9702591880748438, 'global_node_exponent': 0.2821380150233598, 'level_node_exponent': 0.609094317274355, 'group_size_exponent': 0.9878729457110407, 'group_exponent': 0.33274969274803556, 'level_exponent': 0.32631114560031227, 'cooldown_epochs': 0.27960180498723386, 'proposal_limit': 0.6000398515996272, 'accept_loss_increase': 0.940221824763736, 'accept_accuracy_drop': 0.46179185089743646, 'grow_threshold': 0.6410991617052253} halved -> {'dead_wake_threshold': 0.010392448318032821, 'dead_drop_threshold': 0.38084179960882886, 'target_group_size': 0.22338693345393967, 'min_group_size': 0.3602439970213886, 'max_group_size': 0.296099020628723, 'tightness': 0.24305133069440904, 'attention_weight': 0.36390699976667074, 'max_memberships_per_node': 0.4623797315466797, 'cofire_threshold': 0.30907229125816454, 'merge_threshold': 0.3563972817910872, 'split_threshold': 0.3164367945546065, 'level_fanout': 0.41962788754790153, 'push_weight': 0.06079078893043588, 'pull_weight': 0.16984033296878887, 'usage_weight': 0.38285254200415736, 'dead_usage_weight': 0.4603433627202869, 'cofire_weight': 0.07534318044625254, 'signal_attention_weight': 0.2699256844118192, 'novelty_weight': 0.15951250416102408, 'saturation_weight': 0.47706338551577815, 'redundancy_weight': 0.20185215833076797, 'group_size_weight': 0.2828402544124046, 'idle_usage_pull': 0.2927906644857464, 'idle_attention_pull': 0.11728609234274029, 'node_pull_weight': 0.23348421728830432, 'overlap_pull_weight': 0.031330421855459756, 'exclusivity_weight': 0.40473198562604557, 'class_coherence_weight': 0.04652910087673501, 'ema_decay': 0.46222163766994123, 'node_wake_threshold': 0.3908353260733627, 'promote_threshold': 0.2884866228155569, 'node_retire_threshold': 0.3159775272888067, 'demote_threshold': 0.18632840016910457, 'consensus_checks': 0.4592408757617808, 'promote_threshold_level_decay': 0.4742505856627918, 'idle_pull_min_group_size': 0.2574071397181541, 'base_cost': 0.4851295940374219, 'global_node_exponent': 0.1410690075116799, 'level_node_exponent': 0.3045471586371775, 'group_size_exponent': 0.49393647285552034, 'group_exponent': 0.16637484637401778, 'level_exponent': 0.16315557280015613, 'cooldown_epochs': 0.13980090249361693, 'proposal_limit': 0.3000199257998136, 'accept_loss_increase': 0.470110912381868, 'accept_accuracy_drop': 0.23089592544871823, 'grow_threshold': 0.32054958085261265} | 2 | -0.251 | +0.6028 | -0.005260 | -3.0 | -6.0 | +0.018 | 17.0 |
| growth_penalty.global_node_exponent: 1.1757411577882568 doubled -> 2.3514823155765137 | 2 | -0.252 | +0.5821 | -0.009517 | -2.0 | -8.0 | -0.050 | 16.4 |
| graph.node_bank_size: 2 doubled -> 4 | 2 | -0.244 | +0.5610 | -0.007860 | +0.5 | -1.0 | -0.002 | 15.8 |
| automation.proposal_limit: 6 doubled -> 12 | 2 | -0.237 | +0.5380 | -0.007198 | -1.0 | -2.0 | -0.008 | 15.1 |
| graph.max_levels: 4 doubled -> 8 | 2 | -0.186 | +0.5244 | -0.007906 | -1.5 | -6.0 | +0.006 | 14.8 |
| signals.dead_drop_threshold: 0.4846030355301179 halved -> 0.24230151776505895 | 2 | -0.239 | +0.5179 | -0.008806 | -1.0 | -5.0 | -0.028 | 14.6 |
| grouping.split_threshold: 0.5046399978231648 halved -> 0.2523199989115824 | 2 | -0.125 | +0.3735 | -0.004897 | -1.5 | -6.0 | +0.041 | 10.5 |
| automation.accept_loss_increase: 0.3881102441810737 doubled -> 0.7762204883621474 | 2 | -0.121 | +0.3498 | -0.002371 | -1.5 | -3.0 | -0.007 | 9.8 |
| automation.cooldown_epochs: 1 doubled -> 2 | 2 | -0.131 | +0.3464 | -0.000588 | -2.5 | -5.0 | +0.017 | 9.8 |
| signals.node_retire_threshold: -1.2049663263998434 halved -> -0.6024831631999217 | 2 | -0.129 | +0.3425 | +0.000409 | -1.5 | -3.0 | +0.024 | 9.6 |
| grouping.attention_weight: 0.4009335277717969 halved -> 0.20046676388589846 | 2 | -0.131 | +0.3361 | -0.000852 | -1.0 | -2.0 | +0.005 | 9.5 |
| automation.accept_accuracy_drop: 0.11293139365392335 doubled -> 0.2258627873078467 | 2 | -0.134 | +0.3304 | -0.001828 | -1.5 | -3.0 | -0.002 | 9.3 |
| data.batch_size: 16 doubled -> 32 | 2 | -0.119 | +0.3294 | -0.005227 | -1.0 | -5.0 | +0.021 | 9.3 |
| signals.dead_usage_weight: 0.6376097442803763 doubled -> 1.2752194885607526 | 2 | -0.119 | +0.3284 | +0.000805 | -1.5 | -3.0 | +0.003 | 9.2 |
| signals.promote_threshold: 2.567624996400316 halved -> 1.283812498200158 | 2 | -0.124 | +0.3245 | +0.000890 | -1.5 | -3.0 | -0.029 | 9.1 |
| signals.usage_weight: 0.2878805377787026 halved -> 0.1439402688893513 | 2 | -0.125 | +0.3191 | -0.002140 | -1.0 | -2.0 | -0.030 | 9.0 |
| signals.idle_attention_pull: 0.6238989310465481 halved -> 0.31194946552327407 | 2 | -0.120 | +0.3174 | +0.001121 | -1.5 | -3.0 | -0.014 | 8.9 |
| grouping.nursery_usage_min: 0.08 doubled -> 0.16 | 2 | -0.119 | +0.3139 | -0.006399 | -0.5 | -3.5 | -0.010 | 8.8 |
| signals.promote_threshold: 2.567624996400316 doubled -> 5.135249992800632 | 2 | -0.120 | +0.3128 | -0.002786 | -2.0 | -8.0 | -0.006 | 8.8 |
| signals.cofire_weight: 0.8880663135852858 halved -> 0.4440331567926429 | 2 | -0.134 | +0.3126 | -0.005580 | -1.0 | -8.0 | -0.001 | 8.8 |
| data.data_fraction: 0.5690443689615098 halved -> 0.2845221844807549 | 2 | -0.118 | +0.3115 | -0.001413 | -1.5 | -3.0 | +0.076 | 8.8 |
| signals.class_coherence_weight: 0.7948669376731408 doubled -> 1.5897338753462815 | 2 | -0.125 | +0.3109 | -0.001408 | -1.5 | -3.0 | -0.026 | 8.8 |
| grouping.target_group_size: 11 doubled -> 22 | 2 | -0.119 | +0.3089 | -0.005449 | -0.5 | -1.0 | -0.015 | 8.7 |
| data.augment_vflip: True -> False | 2 | -0.123 | +0.3080 | -0.001362 | -1.5 | -3.0 | +0.015 | 8.7 |
| data.data_fraction: 0.5690443689615098 doubled -> 1.1380887379230196 | 2 | -0.125 | +0.3050 | -0.001558 | -2.0 | -5.0 | -0.006 | 8.6 |
| grouping.nursery_graduate_cofire: 0.3 doubled -> 0.6 | 2 | -0.126 | +0.3039 | -0.004755 | -0.5 | -2.0 | -0.006 | 8.6 |
| train.label_smoothing: 0.012594810374144984 halved -> 0.006297405187072492 | 2 | -0.133 | +0.3027 | -0.001120 | -1.5 | -3.0 | +0.013 | 8.5 |
| growth_penalty.soft_node_budget: 620 halved -> 310 | 2 | -0.120 | +0.3027 | -0.003662 | -1.0 | -2.0 | +0.031 | 8.5 |
| automation.accept_loss_increase: 0.3881102441810737 halved -> 0.19405512209053685 | 2 | -0.131 | +0.3015 | -0.002021 | -1.5 | -3.5 | +0.016 | 8.5 |
| grouping.max_memberships_per_node: 4 doubled -> 8 | 2 | -0.118 | +0.3011 | -0.001142 | -1.5 | -3.0 | -0.010 | 8.5 |
| data.num_workers: 0 doubled -> 1 | 2 | -0.123 | +0.3007 | -0.002483 | -1.0 | -2.0 | -0.036 | 8.5 |
| grouping.target_group_size: 11 halved -> 6 | 2 | -0.125 | +0.3004 | -0.002475 | -1.0 | -2.0 | +0.003 | 8.5 |
| signals.ema_decay: 0.815752438942486 halved -> 0.407876219471243 | 2 | -0.128 | +0.2986 | -0.005108 | -0.5 | -1.0 | -0.006 | 8.4 |
| data.val_split: 0.1 doubled -> 0.2 | 2 | -0.119 | +0.2986 | -0.005742 | +0.0 | +0.0 | +0.013 | 8.4 |
| signals.node_wake_threshold: 2.567624996400316 doubled -> 5.135249992800632 | 2 | -0.129 | +0.2964 | +0.000247 | -1.0 | -2.0 | +0.019 | 8.3 |
| grouping.min_group_size: 6 halved -> 3 | 2 | -0.119 | +0.2958 | -0.004863 | -0.5 | -1.0 | -0.019 | 8.3 |
| data.augment_color_jitter: 0.01790125600395509 doubled -> 0.03580251200791018 | 2 | -0.124 | +0.2954 | -0.001273 | -2.0 | -5.0 | -0.007 | 8.3 |
| data.augment_rotation_deg: 2.9480806174681398 halved -> 1.4740403087340699 | 2 | -0.120 | +0.2937 | -0.005322 | -0.5 | -2.0 | -0.019 | 8.3 |
| graph.max_nodes: 620 halved -> 310 | 2 | -0.125 | +0.2922 | -0.000854 | -1.5 | -3.0 | +0.017 | 8.2 |
| signals.idle_pull_min_group_size: 2 halved -> 1 | 2 | -0.121 | +0.2919 | +0.001369 | -1.0 | -2.0 | +0.011 | 8.2 |
| factor_adaptation.enabled: True -> False | 2 | -0.123 | +0.2916 | +0.005759 | -3.0 | -6.0 | +0.081 | 8.2 |
| train.compile: False -> True | 2 | -0.120 | +0.2907 | +0.004002 | -2.0 | -4.0 | +0.006 | 8.2 |
| data.augment_rotation_deg: 2.9480806174681398 doubled -> 5.8961612349362795 | 2 | -0.126 | +0.2891 | -0.000806 | -1.5 | -3.0 | +0.049 | 8.1 |
| signals.idle_attention_pull: 0.6238989310465481 doubled -> 1.2477978620930963 | 2 | -0.120 | +0.2884 | -0.002817 | -1.0 | -5.0 | +0.037 | 8.1 |
| train.min_learning_rate: 1.6736223934954757e-05 halved -> 8.368111967477379e-06 | 2 | -0.119 | +0.2839 | -0.005465 | +0.0 | +0.0 | -0.010 | 8.0 |
| factor_adaptation.learning_rate: 0.03793150008251445 doubled -> 0.0758630001650289 | 2 | -0.119 | +0.2784 | -0.003212 | +1.5 | +1.0 | -0.029 | 7.8 |
| grouping.max_group_size: 60 halved -> 30 | 2 | -0.124 | +0.2750 | -0.003123 | -0.5 | -0.5 | +0.043 | 7.7 |
| growth_penalty.group_size_exponent: 1.1863021054143637 doubled -> 2.3726042108287273 | 2 | -0.125 | +0.2712 | -0.000167 | -1.5 | -3.0 | +0.039 | 7.6 |
| grouping.nursery_max_epochs: 8 doubled -> 16 | 2 | -0.035 | +0.2681 | -0.001358 | -0.5 | -1.0 | +0.098 | 7.5 |
| grouping.nursery_max_epochs: 8 halved -> 4 | 2 | -0.112 | +0.2549 | -0.001336 | -1.0 | -2.0 | -0.012 | 7.2 |
| data.category_fraction: 0.9952820604325998 doubled -> 1.9905641208651996 | 2 | -0.066 | +0.2050 | -0.001364 | -0.5 | -1.0 | +0.027 | 5.8 |
| growth_penalty.group_exponent: 1.1410576170238007 doubled -> 2.2821152340476014 | 2 | -0.039 | +0.1521 | +0.001233 | -1.0 | -2.0 | +0.104 | 4.3 |
| data.augment_color_jitter: 0.01790125600395509 halved -> 0.008950628001977545 | 2 | -0.027 | +0.1281 | -0.005149 | +1.0 | +2.0 | +0.103 | 3.6 |
| signals.dead_drop_threshold: 0.4846030355301179 doubled -> 0.9692060710602358 | 2 | -0.020 | +0.1267 | +0.006649 | -1.5 | -3.0 | +0.046 | 3.6 |
| signals.saturation_weight: 1.25848044716059 halved -> 0.629240223580295 | 2 | -0.001 | +0.1143 | +0.004592 | -1.0 | -2.0 | +0.021 | 3.2 |
| signals.dead_wake_threshold: 0.6630261826258068 halved -> 0.3315130913129034 | 2 | -0.017 | +0.1048 | +0.004375 | -1.0 | -2.0 | +0.072 | 3.0 |
| grouping.nursery_graduate_cofire: 0.3 halved -> 0.15 | 2 | -0.016 | +0.0908 | +0.004859 | -1.0 | -2.0 | +0.029 | 2.6 |
| signals.node_wake_threshold: 2.567624996400316 halved -> 1.283812498200158 | 2 | -0.001 | +0.0897 | +0.002791 | -1.5 | -5.0 | +0.007 | 2.5 |
| grouping.merge_threshold: 0.7069425970316139 doubled -> 1.4138851940632278 | 2 | -0.004 | +0.0834 | +0.005134 | -1.0 | -2.0 | +0.006 | 2.3 |
| signals.pull_weight: 2.1559325767492172 doubled -> 4.3118651534984345 | 2 | +0.002 | +0.0753 | +0.003153 | -1.0 | -2.0 | +0.017 | 2.1 |
| model.stage_widths: [56, 112, 224] halved -> [28, 56, 112] | 2 | -0.009 | +0.0634 | +0.002019 | -1.0 | -3.0 | +0.010 | 1.8 |
| growth_penalty.level_node_exponent: 1.1586054486249835 halved -> 0.5793027243124917 | 2 | -0.006 | +0.0630 | +0.005713 | -1.0 | -2.0 | +0.037 | 1.8 |
| train.learning_rate: 0.0018141715828036726 doubled -> 0.003628343165607345 | 2 | +0.007 | -0.0607 | +0.007759 | -1.5 | -4.0 | +0.086 | 1.7 |
| signals.novelty_weight: 0.12031915614811206 doubled -> 0.24063831229622412 | 2 | -0.010 | +0.0593 | +0.002750 | +1.0 | +0.0 | +0.069 | 1.7 |
| data.augment_cutout_prob: 0.43147889555685853 doubled -> 0.8629577911137171 | 2 | +0.004 | +0.0557 | +0.006092 | -1.0 | -2.0 | +0.025 | 1.6 |
| grouping.max_memberships_per_node: 4 halved -> 2 | 2 | -0.005 | +0.0531 | +0.003708 | -1.0 | -2.0 | +0.058 | 1.5 |
| signals.pull_weight: 2.1559325767492172 halved -> 1.0779662883746086 | 2 | +0.008 | -0.0529 | +0.001562 | +2.0 | +2.5 | +0.056 | 1.5 |
| data.augment_cutout_prob: 0.43147889555685853 halved -> 0.21573944777842927 | 2 | -0.003 | +0.0502 | +0.001512 | -0.5 | -1.0 | +0.011 | 1.4 |
| signals.push_weight: 2.5875168323585327 doubled -> 5.175033664717065 | 2 | +0.002 | -0.0460 | +0.002790 | +4.0 | +3.0 | -0.000 | 1.3 |
| factor_adaptation.sensitivities: {'dead_wake_threshold': 0.020784896636065642, 'dead_drop_threshold': 0.7616835992176577, 'target_group_size': 0.44677386690787935, 'min_group_size': 0.7204879940427772, 'max_group_size': 0.592198041257446, 'tightness': 0.4861026613888181, 'attention_weight': 0.7278139995333415, 'max_memberships_per_node': 0.9247594630933594, 'cofire_threshold': 0.6181445825163291, 'merge_threshold': 0.7127945635821744, 'split_threshold': 0.632873589109213, 'level_fanout': 0.8392557750958031, 'push_weight': 0.12158157786087176, 'pull_weight': 0.33968066593757773, 'usage_weight': 0.7657050840083147, 'dead_usage_weight': 0.9206867254405738, 'cofire_weight': 0.1506863608925051, 'signal_attention_weight': 0.5398513688236384, 'novelty_weight': 0.31902500832204816, 'saturation_weight': 0.9541267710315563, 'redundancy_weight': 0.40370431666153594, 'group_size_weight': 0.5656805088248092, 'idle_usage_pull': 0.5855813289714928, 'idle_attention_pull': 0.23457218468548058, 'node_pull_weight': 0.46696843457660864, 'overlap_pull_weight': 0.06266084371091951, 'exclusivity_weight': 0.8094639712520911, 'class_coherence_weight': 0.09305820175347002, 'ema_decay': 0.9244432753398825, 'node_wake_threshold': 0.7816706521467254, 'promote_threshold': 0.5769732456311139, 'node_retire_threshold': 0.6319550545776134, 'demote_threshold': 0.37265680033820914, 'consensus_checks': 0.9184817515235616, 'promote_threshold_level_decay': 0.9485011713255836, 'idle_pull_min_group_size': 0.5148142794363082, 'base_cost': 0.9702591880748438, 'global_node_exponent': 0.2821380150233598, 'level_node_exponent': 0.609094317274355, 'group_size_exponent': 0.9878729457110407, 'group_exponent': 0.33274969274803556, 'level_exponent': 0.32631114560031227, 'cooldown_epochs': 0.27960180498723386, 'proposal_limit': 0.6000398515996272, 'accept_loss_increase': 0.940221824763736, 'accept_accuracy_drop': 0.46179185089743646, 'grow_threshold': 0.6410991617052253} doubled -> {'dead_wake_threshold': 0.041569793272131284, 'dead_drop_threshold': 1.5233671984353154, 'target_group_size': 0.8935477338157587, 'min_group_size': 1.4409759880855544, 'max_group_size': 1.184396082514892, 'tightness': 0.9722053227776362, 'attention_weight': 1.455627999066683, 'max_memberships_per_node': 1.8495189261867189, 'cofire_threshold': 1.2362891650326582, 'merge_threshold': 1.4255891271643488, 'split_threshold': 1.265747178218426, 'level_fanout': 1.6785115501916061, 'push_weight': 0.24316315572174352, 'pull_weight': 0.6793613318751555, 'usage_weight': 1.5314101680166294, 'dead_usage_weight': 1.8413734508811477, 'cofire_weight': 0.3013727217850102, 'signal_attention_weight': 1.0797027376472768, 'novelty_weight': 0.6380500166440963, 'saturation_weight': 1.9082535420631126, 'redundancy_weight': 0.8074086333230719, 'group_size_weight': 1.1313610176496185, 'idle_usage_pull': 1.1711626579429857, 'idle_attention_pull': 0.46914436937096116, 'node_pull_weight': 0.9339368691532173, 'overlap_pull_weight': 0.12532168742183902, 'exclusivity_weight': 1.6189279425041823, 'class_coherence_weight': 0.18611640350694003, 'ema_decay': 1.848886550679765, 'node_wake_threshold': 1.5633413042934508, 'promote_threshold': 1.1539464912622277, 'node_retire_threshold': 1.2639101091552267, 'demote_threshold': 0.7453136006764183, 'consensus_checks': 1.8369635030471232, 'promote_threshold_level_decay': 1.8970023426511673, 'idle_pull_min_group_size': 1.0296285588726164, 'base_cost': 1.9405183761496876, 'global_node_exponent': 0.5642760300467196, 'level_node_exponent': 1.21818863454871, 'group_size_exponent': 1.9757458914220813, 'group_exponent': 0.6654993854960711, 'level_exponent': 0.6526222912006245, 'cooldown_epochs': 0.5592036099744677, 'proposal_limit': 1.2000797031992545, 'accept_loss_increase': 1.880443649527472, 'accept_accuracy_drop': 0.9235837017948729, 'grow_threshold': 1.2821983234104506} | 2 | +0.005 | -0.0456 | +0.004035 | +1.5 | +1.5 | +0.016 | 1.3 |
| signals.attention_weight: 0.6944832192327566 halved -> 0.3472416096163783 | 2 | +0.007 | +0.0417 | +0.008044 | -1.5 | -3.0 | +0.032 | 1.2 |
| growth_penalty.group_size_exponent: 1.1863021054143637 halved -> 0.5931510527071818 | 2 | +0.000 | +0.0400 | +0.001744 | -0.5 | -1.0 | +0.061 | 1.1 |
| data.val_split: 0.1 halved -> 0.05 | 2 | -0.005 | +0.0395 | +0.004048 | -1.0 | -2.0 | +0.006 | 1.1 |
| train.amp: True -> False | 2 | +0.011 | -0.0382 | +0.005989 | -1.0 | -2.0 | +0.003 | 1.1 |
| grouping.nursery_novelty_min: 0.35 doubled -> 0.7 | 2 | -0.002 | +0.0364 | +0.004399 | -1.0 | -2.5 | +0.043 | 1.0 |
| grouping.tier2_growth_floor: 0.2 halved -> 0.1 | 2 | +0.006 | -0.0337 | +0.005878 | -1.0 | -2.0 | +0.072 | 0.9 |
| growth_penalty.level_exponent: 1.2760351845553202 halved -> 0.6380175922776601 | 2 | -0.001 | +0.0335 | +0.004199 | -1.0 | -2.0 | +0.030 | 0.9 |
| signals.cofire_weight: 0.8880663135852858 doubled -> 1.7761326271705715 | 2 | +0.002 | -0.0320 | +0.008706 | -1.0 | -2.5 | +0.050 | 0.9 |
| factor_adaptation.max_adjustment: 0.7122844914361197 halved -> 0.35614224571805986 | 2 | +0.003 | +0.0318 | +0.004239 | -1.0 | -2.0 | +0.017 | 0.9 |
| data.image_size: 32 halved -> 16 | 2 | -0.000 | +0.0317 | +0.009168 | -1.5 | -3.0 | +0.094 | 0.9 |
| grouping.merge_threshold: 0.7069425970316139 halved -> 0.35347129851580694 | 2 | +0.004 | +0.0315 | +0.004248 | -1.0 | -2.0 | +0.011 | 0.9 |
| train.scheduler: cosine -> none | 2 | +0.002 | +0.0300 | +0.004285 | -1.0 | -2.0 | -0.003 | 0.8 |
| grouping.tightness: 0.7848032253801661 halved -> 0.39240161269008306 | 2 | +0.007 | -0.0287 | +0.005752 | -1.0 | -2.0 | +0.086 | 0.8 |
| signals.idle_pull_min_group_size: 2 doubled -> 4 | 2 | +0.007 | -0.0274 | +0.000461 | +4.0 | +4.5 | -0.016 | 0.8 |
| signals.overlap_pull_weight: 1.110073121822509 doubled -> 2.220146243645018 | 2 | +0.004 | -0.0268 | +0.010570 | -1.5 | -3.0 | +0.063 | 0.8 |
| signals.overlap_pull_weight: 1.110073121822509 halved -> 0.5550365609112545 | 2 | +0.004 | +0.0259 | +0.007013 | -1.0 | -2.0 | +0.017 | 0.7 |
| signals.promote_threshold_level_decay: 0.6042929233686778 halved -> 0.3021464616843389 | 2 | +0.006 | -0.0257 | +0.003604 | +1.5 | +1.5 | +0.004 | 0.7 |
| signals.idle_usage_pull: 1.4112196662606094 halved -> 0.7056098331303047 | 2 | +0.005 | -0.0257 | +0.003564 | +1.5 | +1.5 | +0.031 | 0.7 |
| graph.max_levels: 4 halved -> 2 | 2 | +0.001 | -0.0255 | +0.005674 | -1.0 | -2.0 | +0.001 | 0.7 |
| train.min_learning_rate: 1.6736223934954757e-05 doubled -> 3.3472447869909515e-05 | 2 | +0.008 | -0.0241 | +0.004294 | +0.0 | +0.0 | +0.070 | 0.7 |
| grouping.tier2_growth_floor: 0.2 doubled -> 0.4 | 2 | +0.000 | +0.0233 | +0.005549 | -0.5 | -1.0 | +0.003 | 0.7 |
| factor_adaptation.max_adjustment: 0.7122844914361197 doubled -> 1.4245689828722394 | 2 | +0.004 | -0.0216 | +0.007778 | -1.0 | -2.0 | +0.013 | 0.6 |
| data.batch_size: 16 halved -> 8 | 2 | +0.001 | -0.0211 | +0.001794 | +0.0 | +0.5 | +0.070 | 0.6 |
| adaptive.grow_threshold: 0.5923486928882625 doubled -> 1.184697385776525 | 2 | -0.000 | -0.0202 | +0.005539 | -1.0 | -2.0 | +0.042 | 0.6 |
| growth_penalty.level_node_exponent: 1.1586054486249835 doubled -> 2.317210897249967 | 2 | +0.007 | +0.0197 | +0.002370 | -1.0 | -5.0 | +0.070 | 0.6 |
| signals.node_retire_threshold: -1.2049663263998434 doubled -> -2.4099326527996867 | 2 | +0.001 | +0.0188 | +0.006104 | -1.5 | -3.5 | +0.026 | 0.5 |
| automation.proposal_limit: 6 halved -> 3 | 2 | +0.002 | -0.0186 | +0.005499 | -1.0 | -2.0 | +0.027 | 0.5 |
| signals.promote_threshold_level_decay: 0.6042929233686778 doubled -> 1.2085858467373556 | 2 | +0.001 | -0.0185 | +0.005497 | -1.0 | -2.0 | +0.054 | 0.5 |
| growth_penalty.base_cost: 0.2430715368474504 halved -> 0.1215357684237252 | 2 | -0.006 | -0.0178 | +0.002923 | +2.0 | +2.0 | +0.001 | 0.5 |
| graph.test_level_limits: [4] halved -> [2] | 2 | +0.003 | -0.0173 | +0.006057 | -1.0 | -3.0 | +0.015 | 0.5 |
| grouping.nursery_novelty_min: 0.35 halved -> 0.175 | 2 | +0.004 | +0.0170 | +0.003214 | +0.0 | +0.0 | +0.022 | 0.5 |
| growth_penalty.hard_node_budget: 620 doubled -> 1240 | 2 | +0.001 | -0.0169 | +0.002905 | -0.5 | -1.0 | +0.009 | 0.5 |
| adaptive.cooldown_epochs: 1 doubled -> 2 | 2 | +0.000 | -0.0167 | +0.005454 | -1.0 | -2.0 | +0.051 | 0.5 |
| signals.node_pull_weight: 1.0227378766904873 doubled -> 2.0454757533809746 | 2 | +0.007 | -0.0157 | +0.005428 | -1.0 | -2.0 | +0.034 | 0.4 |
| graph.test_level_limits: [4] doubled -> [8] | 2 | +0.005 | -0.0155 | +0.001419 | -0.5 | -2.0 | +0.047 | 0.4 |
| signals.group_size_weight: 0.14686116739173183 doubled -> 0.29372233478346366 | 2 | +0.002 | +0.0150 | +0.007205 | -1.0 | -2.0 | +0.002 | 0.4 |
| signals.exclusivity_weight: 1.6067491951210637 doubled -> 3.2134983902421275 | 2 | -0.002 | -0.0149 | +0.002878 | -0.5 | -1.0 | +0.062 | 0.4 |
| train.epochs: 5 halved -> 2 | 2 | +0.003 | +0.0142 | +0.007274 | -1.0 | -2.0 | -0.004 | 0.4 |
| growth_penalty.soft_node_budget: 620 doubled -> 1240 | 2 | +0.001 | -0.0140 | +0.005384 | -1.0 | -2.0 | -0.001 | 0.4 |
| signals.saturation_weight: 1.25848044716059 doubled -> 2.51696089432118 | 2 | -0.002 | +0.0138 | +0.002478 | -0.5 | -1.5 | +0.059 | 0.4 |
| grouping.nursery_budget: 1 doubled -> 2 | 2 | +0.005 | -0.0134 | +0.008179 | -1.0 | -2.0 | +0.039 | 0.4 |
| model.stage_blocks: [1, 1, 1] doubled -> [2, 2, 2] | 2 | +0.002 | -0.0130 | +0.003238 | -0.5 | -2.5 | +0.068 | 0.4 |
| graph.initial_active_nodes: 1 doubled -> 2 | 2 | +0.008 | -0.0130 | +0.002844 | -0.5 | -1.0 | +0.050 | 0.4 |
| train.weight_decay: 0.00043754062014018355 doubled -> 0.0008750812402803671 | 2 | +0.001 | -0.0126 | +0.002749 | -0.5 | -1.0 | +0.023 | 0.4 |
| grouping.split_threshold: 0.5046399978231648 doubled -> 1.0092799956463296 | 2 | +0.002 | -0.0125 | +0.005348 | -1.0 | -2.0 | +0.046 | 0.4 |
| signals.demote_threshold: -1.4514105871623209 doubled -> -2.9028211743246417 | 2 | +0.001 | +0.0122 | +0.003265 | -1.0 | -3.0 | +0.027 | 0.3 |
| automation.accept_accuracy_drop: 0.11293139365392335 halved -> 0.056465696826961675 | 2 | +0.001 | +0.0121 | +0.010113 | -1.0 | -2.0 | +0.008 | 0.3 |
| train.epochs: 5 doubled -> 10 | 2 | +0.003 | +0.0120 | +0.004736 | -1.0 | -2.0 | +0.018 | 0.3 |
| signals.attention_weight: 0.6944832192327566 doubled -> 1.3889664384655132 | 2 | +0.000 | -0.0115 | +0.003293 | +1.5 | +1.5 | +0.019 | 0.3 |
| signals.exclusivity_weight: 1.6067491951210637 halved -> 0.8033745975605319 | 2 | +0.003 | -0.0114 | +0.005320 | -1.0 | -2.0 | +0.057 | 0.3 |
| growth_penalty.hard_node_budget: 620 halved -> 310 | 2 | +0.002 | -0.0110 | +0.005309 | -1.0 | -2.0 | +0.026 | 0.3 |
| signals.demote_threshold: -1.4514105871623209 halved -> -0.7257052935811604 | 2 | -0.001 | -0.0108 | +0.010258 | -1.5 | -3.0 | +0.064 | 0.3 |
| adaptive.grow_threshold: 0.5923486928882625 halved -> 0.29617434644413126 | 2 | +0.007 | -0.0104 | +0.001114 | +0.0 | +0.0 | -0.002 | 0.3 |
| signals.consensus_checks: 3 doubled -> 6 | 2 | +0.005 | -0.0100 | +0.000193 | +0.0 | +0.0 | +0.041 | 0.3 |
| signals.dead_usage_weight: 0.6376097442803763 halved -> 0.31880487214018816 | 2 | +0.008 | +0.0100 | +0.003810 | +0.5 | -3.0 | +0.010 | 0.3 |
| grouping.cofire_threshold: 0.47277555402974675 halved -> 0.23638777701487337 | 2 | +0.005 | -0.0097 | +0.005564 | -1.0 | -2.5 | +0.015 | 0.3 |
| grouping.tightness: 0.7848032253801661 doubled -> 1.5696064507603322 | 2 | +0.002 | -0.0097 | +0.005276 | -1.0 | -2.0 | +0.022 | 0.3 |
| signals.idle_usage_pull: 1.4112196662606094 doubled -> 2.8224393325212187 | 2 | +0.002 | +0.0092 | +0.004806 | -1.0 | -2.0 | -0.014 | 0.3 |
| grouping.nursery_usage_min: 0.08 halved -> 0.04 | 2 | -0.001 | +0.0091 | +0.004808 | -1.0 | -2.0 | +0.013 | 0.3 |
| signals.redundancy_weight: 0.2183434016393857 halved -> 0.10917170081969285 | 2 | +0.001 | -0.0088 | +0.005255 | -1.0 | -2.0 | +0.039 | 0.2 |
| growth_penalty.level_exponent: 1.2760351845553202 doubled -> 2.5520703691106403 | 2 | +0.004 | +0.0086 | +0.004819 | -1.0 | -2.0 | -0.014 | 0.2 |
| grouping.level_fanout: 5 doubled -> 10 | 2 | +0.003 | -0.0082 | +0.003790 | -1.0 | -3.0 | +0.032 | 0.2 |
| grouping.max_group_size: 60 doubled -> 120 | 2 | -0.004 | -0.0073 | +0.002088 | +0.5 | +1.0 | +0.025 | 0.2 |
| model.dropout: 0.1065398469073007 doubled -> 0.2130796938146014 | 2 | +0.000 | +0.0071 | +0.004858 | -1.0 | -2.0 | +0.035 | 0.2 |
| model.stage_widths: [56, 112, 224] doubled -> [112, 224, 448] | 2 | +0.000 | -0.0070 | +0.002635 | -0.5 | -1.0 | +0.006 | 0.2 |
| signals.consensus_checks: 3 halved -> 2 | 2 | +0.000 | -0.0063 | +0.010129 | -1.5 | -3.0 | +0.085 | 0.2 |
| signals.usage_weight: 0.2878805377787026 doubled -> 0.5757610755574052 | 2 | -0.000 | -0.0061 | +0.005502 | -0.5 | -1.0 | +0.032 | 0.2 |
| signals.dead_wake_threshold: 0.6630261826258068 doubled -> 1.3260523652516136 | 2 | +0.002 | -0.0060 | +0.006794 | -1.5 | -3.5 | +0.001 | 0.2 |
| grouping.attention_weight: 0.4009335277717969 doubled -> 0.8018670555435938 | 2 | +0.005 | -0.0059 | +0.004850 | -0.5 | -2.5 | +0.058 | 0.2 |
| data.category_fraction: 0.9952820604325998 halved -> 0.4976410302162999 | 2 | -0.004 | -0.0059 | +0.003058 | +0.0 | +0.5 | +0.071 | 0.2 |
| signals.redundancy_weight: 0.2183434016393857 doubled -> 0.4366868032787714 | 2 | +0.000 | +0.0059 | +0.009689 | -1.5 | -3.0 | +0.068 | 0.2 |
| signals.node_pull_weight: 1.0227378766904873 halved -> 0.5113689383452437 | 2 | +0.002 | +0.0056 | +0.004895 | -1.0 | -2.0 | +0.030 | 0.2 |
| signals.group_size_weight: 0.14686116739173183 halved -> 0.07343058369586591 | 2 | +0.001 | +0.0049 | +0.004994 | -0.5 | -1.0 | +0.084 | 0.1 |
| grouping.level_fanout: 5 halved -> 2 | 2 | +0.006 | +0.0041 | +0.000814 | +0.0 | +0.0 | -0.012 | 0.1 |
| growth_penalty.group_exponent: 1.1410576170238007 halved -> 0.5705288085119004 | 2 | +0.005 | +0.0041 | -0.001678 | +0.5 | +1.0 | +0.056 | 0.1 |
| growth_penalty.global_node_exponent: 1.1757411577882568 halved -> 0.5878705788941284 | 2 | +0.002 | +0.0041 | +0.001762 | -0.5 | -2.5 | +0.016 | 0.1 |
| graph.node_bank_size: 2 halved -> 1 | 2 | +0.005 | -0.0035 | +0.002715 | -0.5 | -1.0 | +0.027 | 0.1 |
| signals.novelty_weight: 0.12031915614811206 halved -> 0.06015957807405603 | 2 | +0.005 | +0.0032 | +0.004312 | -1.0 | -3.5 | -0.001 | 0.1 |
| signals.class_coherence_weight: 0.7948669376731408 halved -> 0.3974334688365704 | 2 | +0.004 | +0.0031 | +0.004959 | -1.0 | -2.0 | +0.007 | 0.1 |
| graph.max_nodes: 620 doubled -> 1240 | 2 | +0.003 | -0.0020 | +0.002544 | -0.5 | -1.0 | +0.007 | 0.1 |
| train.label_smoothing: 0.012594810374144984 doubled -> 0.025189620748289968 | 2 | -0.000 | +0.0020 | +0.000916 | +0.0 | +0.0 | +0.038 | 0.1 |
| model.dropout: 0.1065398469073007 halved -> 0.05326992345365035 | 2 | +0.001 | -0.0018 | +0.002630 | -0.5 | -1.0 | -0.002 | 0.1 |
| grouping.min_group_size: 6 doubled -> 12 | 2 | +0.002 | -0.0010 | +0.000927 | +0.0 | +0.0 | +0.004 | 0.0 |
| train.weight_decay: 0.00043754062014018355 halved -> 0.00021877031007009178 | 2 | +0.005 | -0.0009 | +0.002567 | -0.5 | -1.0 | +0.014 | 0.0 |
| grouping.cofire_threshold: 0.47277555402974675 doubled -> 0.9455511080594935 | 2 | +0.003 | -0.0002 | +0.007874 | -1.0 | -2.0 | +0.013 | 0.0 |

## Settings the network changed by itself during a run
adaptive.grow_threshold
automation.accept_accuracy_drop
automation.accept_loss_increase
automation.proposal_limit
graph.max_levels
graph.node_bank_size
graph.test_level_limits
grouping.attention_weight
grouping.cofire_threshold
grouping.level_fanout
grouping.max_group_size
grouping.max_memberships_per_node
grouping.merge_threshold
grouping.min_group_size
grouping.split_threshold
grouping.target_group_size
grouping.tightness
growth_penalty.base_cost
growth_penalty.global_node_exponent
growth_penalty.group_exponent
growth_penalty.group_size_exponent
growth_penalty.level_exponent
growth_penalty.level_node_exponent
signals.attention_weight
signals.class_coherence_weight
signals.cofire_weight
signals.consensus_checks
signals.dead_drop_threshold
signals.dead_usage_weight
signals.dead_wake_threshold
signals.demote_threshold
signals.ema_decay
signals.exclusivity_weight
signals.group_size_weight
signals.idle_attention_pull
signals.idle_usage_pull
signals.node_pull_weight
signals.node_retire_threshold
signals.node_wake_threshold
signals.novelty_weight
signals.overlap_pull_weight
signals.promote_threshold
signals.pull_weight
signals.push_weight
signals.redundancy_weight
signals.saturation_weight
signals.usage_weight

## Could not be run
adaptive.enabled: True -> False: AttributeError: 'StaticAdaptiveController' object has no attribute 'bundle'
graph.enabled: True -> False: AttributeError: 'StaticAdaptiveController' object has no attribute 'bundle'
adaptive.enabled: True -> False: AttributeError: 'StaticAdaptiveController' object has no attribute 'bundle'
graph.enabled: True -> False: AttributeError: 'StaticAdaptiveController' object has no attribute 'bundle'

## Not varied
experiment_name = 'all-analysis-v2-pop_up_graph-train-0006-repeat-02': not the network's own
seed = 746554716: not the network's own
device = 'cpu': not the network's own
data.dataset = 'mnist': a word with no other known word to take
data.co_datasets = []: nothing in it to scale
data.root = 'C:\\Users\\morde\\OneDrive\\Desktop\\Adaptive layers by attention\\data': not the network's own
model.name = 'pop_up_graph': a word with no other known word to take
train.warm_start_checkpoint = '': not the network's own
output.root = 'C:\\Users\\morde\\OneDrive\\Desktop\\Adaptive layers by attention\\runs': not the network's own
output.save_every = 1: not the network's own
adaptive.mode = 'pop_up_graph': a word with no other known word to take
graph.mode = 'pop_up_graph': a word with no other known word to take
graph.push_node_strategy = 'first_member': a word with no other known word to take
graph.connectivity_mode = 'level_fanout': a word with no other known word to take
grouping.method = 'cofire_overlap': a word with no other known word to take
automation.grouping_policy = 'cofire_overlap': a word with no other known word to take
automation.signal_policy = 'weighted_push_pull': a word with no other known word to take
automation.edit_policy = 'threshold_band': a word with no other known word to take
automation.validation_policy = 'quick_val_guard': a word with no other known word to take
