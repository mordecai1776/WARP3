# Is the Eye ready: its kept pairs, and the merge rule dry-run on them

## The Eye's kept pairs

| kind | pairs | grown past one node | hold rows | mean rows held (of those) | nodes in all | weights in all |
|---|---|---|---|---|---|---|
| synthetic | 3208 | 11 | 1292 | 3.2 | 3219 | 1654566 |
| concept | 1477 | 150 | 315 | 88.4 | 2638 | 877692 |
| hidden | 119 | 51 | 3 | 191.7 | 170 | 87380 |
| all | 4804 | 212 | 1610 | - | 6027 | 2619638 |

## Dry run of the merge rule (nothing merged)

Concept-kind pairs holding rows: 1610; holding rows of BOTH answers: 204. Twos weighed: 1295245.
By bits alone 1293029 twos would merge - not to be trusted: a pair's weights cost more bits than the few rows it holds, so almost any merge saves bits.
By the fair rule (fewer bits, AND the carrier answers the other's held rows as right as the other itself less its noise, AND both hold rows of both answers): 17922 (6286 turned over).
Taken biggest saving first, with no carrier itself carried: 186 pairs merged away, saving 129764 of the 932385 weights those pairs use.

| the two | rows each | answer alike | carried by | turned over | bits saved | weights saved |
|---|---|---|---|---|---|---|
| concept:task: feature-extraction: SAP + concept:blocks: code: wrong | 256, 14 | 1.00 | concept:task: feature-extraction: SAP | no | 608540 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Information Retrieval (RAG) | 14, 256 | 0.00 | concept:task: feature-extraction: Information Retrieval (RAG) | yes | 608540 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Mobile Applications | 14, 256 | 1.00 | concept:task: feature-extraction: Mobile Applications | no | 608540 | 517 |
| concept:blocks: code: wrong + hidden:hidden 95 | 14, 256 | 0.00 | hidden:hidden 95 | yes | 608540 | 517 |
| concept:task: feature-extraction: API Call + concept:blocks: code: wrong | 256, 14 | 0.00 | concept:task: feature-extraction: API Call | yes | 608540 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: CRM | 14, 256 | 1.00 | concept:task: feature-extraction: CRM | no | 608540 | 517 |
| concept:task: feature-extraction: Named Entity Recognition + concept:blocks: code: wrong | 256, 14 | 1.00 | concept:task: feature-extraction: Named Entity Recognition | no | 608540 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Office Administration | 14, 256 | 1.00 | concept:task: feature-extraction: Office Administration | no | 608539 | 517 |
| concept:task: feature-extraction: Use Apps + concept:blocks: code: wrong | 256, 14 | 1.00 | concept:task: feature-extraction: Use Apps | no | 608539 | 517 |
| concept:task: feature-extraction: Consumer Discretionary Software + concept:blocks: code: wrong | 256, 14 | 0.00 | concept:task: feature-extraction: Consumer Discretionary Software | yes | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Productivity Tools Integration | 14, 256 | 1.00 | concept:task: feature-extraction: Productivity Tools Integration | no | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Robotic Process Automation (RPA) | 14, 256 | 0.99 | concept:task: feature-extraction: Robotic Process Automation (RPA) | no | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Code Interpreters | 14, 256 | 1.00 | concept:task: feature-extraction: Code Interpreters | no | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: AI Model Integration | 14, 256 | 0.00 | concept:task: feature-extraction: AI Model Integration | yes | 608539 | 517 |
| concept:task: feature-extraction: Utilities Software + concept:blocks: code: wrong | 256, 14 | 0.00 | concept:task: feature-extraction: Utilities Software | yes | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Web APIs | 14, 256 | 0.00 | concept:task: feature-extraction: Web APIs | yes | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Web Browser Agent | 14, 256 | 0.03 | concept:task: feature-extraction: Web Browser Agent | yes | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Accounting & Finance | 14, 256 | 0.07 | concept:task: feature-extraction: Accounting & Finance | yes | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Git Operations | 14, 256 | 0.64 | concept:task: feature-extraction: Git Operations | yes | 608539 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Identity and Access Management (IAM) | 14, 256 | 1.00 | concept:task: feature-extraction: Identity and Access Management (IAM) | no | 608538 | 517 |
| concept:task: feature-extraction: Cloud Platforms + concept:blocks: code: wrong | 256, 14 | 0.52 | concept:task: feature-extraction: Cloud Platforms | no | 608538 | 517 |
| concept:blocks: code: wrong + concept:blocks: multimodal: wrong | 14, 223 | 1.00 | concept:blocks: multimodal: wrong | no | 608536 | 517 |
| concept:sphere + concept:blocks: code: wrong | 256, 14 | 1.00 | concept:sphere | no | 608520 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: IoT Platforms | 14, 256 | 0.99 | concept:task: feature-extraction: IoT Platforms | no | 608520 | 517 |
| concept:blocks: code: wrong + concept:task: feature-extraction: Quantum Computing | 14, 256 | 1.00 | concept:task: feature-extraction: Quantum Computing | no | 608519 | 517 |
| concept:blocks: code: wrong + hidden:hidden 19 | 14, 256 | 0.74 | hidden:hidden 19 | no | 608518 | 517 |
| concept:blocks: code: wrong + concept:blocks: logic: right | 14, 101 | 0.91 | concept:blocks: logic: right | no | 608511 | 517 |
| concept:blocks: code: wrong + concept:blocks: logic: wrong | 14, 101 | 0.19 | concept:blocks: logic: wrong | yes | 608510 | 517 |
| concept:blocks: code: wrong + concept:blocks: fleet: wrong | 14, 68 | 0.85 | concept:blocks: fleet: wrong | no | 608488 | 517 |
| concept:task: image-classification: automobile + concept:blocks: code: wrong | 102, 14 | 0.97 | concept:task: image-classification: automobile | no | 608464 | 517 |
| concept:blocks: code: wrong + concept:task: image-classification: bird | 14, 102 | 0.98 | concept:task: image-classification: bird | no | 608464 | 517 |
| concept:blocks: code: wrong + concept:task: image-classification: deer | 14, 102 | 1.00 | concept:task: image-classification: deer | no | 608463 | 517 |
| concept:blocks: code: wrong + concept:parts: deer: deer | 14, 46 | 1.00 | concept:parts: deer: deer | no | 608461 | 517 |
| concept:blocks: code: wrong + concept:parts: deer: deer antlers | 14, 46 | 0.18 | concept:parts: deer: deer antlers | no | 608460 | 517 |
| concept:blocks: code: wrong + concept:decide: gate_accepts: refuse | 14, 83 | 0.23 | concept:decide: gate_accepts: refuse | yes | 608436 | 517 |
| concept:decide: gate_accepts: accept + concept:blocks: code: wrong | 83, 14 | 0.72 | concept:decide: gate_accepts: accept | no | 608430 | 517 |
| concept:blocks: code: wrong + concept:parts: horse: horse mane | 14, 33 | 0.00 | concept:parts: horse: horse mane | yes | 608428 | 517 |
| concept:blocks: code: wrong + concept:blocks: fleet: right | 14, 68 | 0.24 | concept:blocks: fleet: right | no | 608419 | 517 |
| concept:blocks: code: wrong + concept:blocks: chat: right | 14, 29 | 0.67 | concept:blocks: chat: right | no | 608411 | 517 |
| concept:blocks: code: wrong + concept:blocks: chat: wrong | 14, 29 | 1.00 | concept:blocks: chat: wrong | no | 608408 | 517 |

On few rows weights outweigh answers, so a merge is cheap to accept. Read each line with its rows.
