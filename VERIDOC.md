# VeriDoc v3: Does the Detector See the Lie, or Just the Tool?

**A small, honest stress test for AI-edited identity documents. It runs for free on a MacBook M4 (16 GB) plus free cloud tiers.**

| | |
|---|---|
| **Document** | Research plan, v3 (re-scoped) |
| **Date** | 6 December 2026 |
| **Author** | _(your name)_ |
| **Status** | **Plan only. Nothing in v3 has been run.** Every v3 result is `NOT YET MEASURED`. |
| **Decision** | **GO, but narrowed and time-boxed.** The v2 proposal as written is a **NO-GO** (reasons in [§2](#2-verdict-go-or-no-go)). |
| **Replaces** | The v2 proposal (kept unchanged by the author; not in the public repository). |
| **Prior work** | VeriDoc v1 (Jul–Sep 2026). Its archived plan (kept by the author; not in the public repository) is the only source for v1 numbers. |

---

## 0. How to read this document

This document has three kinds of numbers. Each one is labelled.

1. **v1 numbers.** They were measured in the old project and are quoted from the archive, each with its protocol. Their artifacts were deleted, so they are motivation, not results.
2. **Numbers reported by other people.** These come from papers or vendor reports and are marked *"reported by …"*. They are not our measurements. Each source is listed in [Appendix B](#appendix-b--sources-and-verification-status).
3. **v3 numbers.** None exist yet. Every one is `NOT YET MEASURED`.

**Planning estimates** (memory, disk space, hours) are marked *estimate*. The pilot in Phase 1 replaces them with measured values.

---

## 1. The project in plain words

### What it does

Many companies now use software that looks at a photo of an ID card or passport and decides whether someone has edited it. VeriDoc v3 **tests those detectors**. It asks one simple question:

> When a detector says *"this document was edited"*, did it notice **the change**, or did it only notice that **an AI program touched the image**?

### A simple example

A bank app asks a new customer for a photo of their passport.

1. A fraudster takes a passport photo and tells an AI image editor: *"change the birth year from 1998 to 1988."* The result looks perfect to a human.
2. The bank's forgery detector says: **"edited, 97% sure."** That looks like a success.
3. Now take a **genuine** passport photo. Give it to the same AI editor with the instruction *"change nothing."* No fact on the document changes.
4. If the detector **also** says "edited, 97% sure", it never found the lie. It found the **fingerprint of the AI tool**.

That has two bad consequences:

- **Honest customers get rejected** if their photo went through any similar AI processing.
- **Fraudsters get through** if they use a different AI tool, or print the fake and photograph it again, because the tool's fingerprint disappears while the lie stays.

An everyday comparison: a sniffer dog trained only on one smuggler's bags may learn the smell of **the bags**, not the smell of the drugs. VeriDoc v3 checks which smell the dog learned.

### Who would use it

- **ML engineers and fraud teams** at banks, fintechs, marketplaces and identity-verification vendors who must choose a forgery detector or check one they already use.
- **Researchers** who build forgery benchmarks and need a control that exposes this kind of cheating.
- **Risk and audit teams** who need evidence that a detector works on attacks it was not trained on.
- **You, in interviews.** The project shows you can design a test that catches a model taking a shortcut, which is a core ML-engineering skill.

### Why it matters now

- AI editors have made document edits cheap. In November 2025 a Bengaluru engineer publicly showed realistic fake Aadhaar and PAN cards made with Google's Nano Banana Pro, *reported by* Deccan Herald and the OECD AI incident monitor.
- One large verification vendor *reports* that digitally edited IDs were 17% of its confirmed fraud in its 2026–27 report, up from 5% in 2024 (Sumsub, self-reported platform data).
- Several 2026 papers show that existing detectors fail on AI-edited documents ([§3.3](#33-academic-work)). In the sources checked for this plan, **none tests whether a detector that seems to work on ID documents is detecting the edit or the editor**. That is the gap ([§3.4](#34-the-gap)).

### What it is not

Not a fraud gate. Not a product. Not trained on real fraud. Not certified. No face matching, no liveness. It uses **only mock documents of fictional people with computer-generated faces** (MIDV-2020).

### What you will deliver

1. An **open test set** built from MIDV-2020 mock documents: AI edits plus "change nothing" controls.
2. A **test protocol** of four checks that anyone can run on their own detector ([§8](#8-evaluation-protocol)).
3. A **short technical report** (arXiv-style), including negative results.
4. A **small demo** that runs free in a web browser, so images never leave the user's computer.
5. A **public repository** where `make reproduce` regenerates every number in the report.

---

## 2. Verdict: go or no-go

### Short answer

- **The v2 proposal as written: NO-GO.** 2026 research has already answered most of its questions (table below).
- **A narrower v3: GO.** It is time-boxed to about 10–14 weeks of part-time work (target, not a promise), with kill checks that tell you when to stop.

### What 2026 research already answers (so v3 drops it as a headline)

| v2 part | What was published in 2025–2026 | Decision for v3 |
|---|---|---|
| RQ2: generative edits defeat classical detectors | **AIForge-Doc** (Feb 2026), on AI-inpainted receipts and forms, *reports* zero-shot image AUC of 0.751 for TruFor, 0.563 for a DocTamper-trained model and 0.509 for GPT-4o. **FantasyID** (IJCB 2025) *reports* that TruFor reaches AUC 93.5 yet misses 62.0% of forgeries at a threshold set for 10% false alarms. | **Answered.** Not a contribution any more. |
| RQ5: cross-dataset transfer, with DocTamper as the held-out set | **DocForge-Bench** (Mar 2026) scores 14 methods zero-shot on 8 datasets, DocTamper included. It *reports* "moderate Pixel-AUC (≥0.76) yet near-zero Pixel-F1" at a fixed threshold. | **Largely answered.** DocTamper becomes an optional harness check ([§6.7](#67-doctamper-optional-and-only-if-your-access-terms-cover-you)). |
| Arm A4: zero-shot VLM judge | Vidit et al. (BMVC-W 2025), TextShield-R1 (AAAI 2026), the 2026 ID-document survey, AIForge-Doc: open VLMs are weak zero-shot; GPT-4o is mixed. | **Mostly answered.** Kept only as a cheap baseline. |
| RQ3: frozen foundation features | Tapia & Busch (2025): DINOv2 was best for ID-card presentation attack detection. AIGDoc (Sep 2026): a fine-tuned Perception Encoder helps on documents. | **Partly answered.** Kept as one arm, not claimed as new. |
| §10: full verification API as a testbed | Large build, little research value now. | **Cut** to a small decision script plus the demo. |
| Classical forgery corpus v2 (9 attacks) | SIDTD (Scientific Data 2024) already forges MIDV-2020 with crop-and-replace and inpainting; v1 already measured classical attacks. | **Cut** to one classical baseline attack. |

### Why v3 is still worth building (the open gap)

As far as the sources checked on 6 December 2026 show (**re-check in Phase 0**):

1. **Modern open-weight instruction editors have not been tested on ID documents.** FantasyID used 2023-era text editors (DiffSTE, TextDiffuser-2) on fantasy card designs. AIForge-Doc and AIGDoc use modern editors but cover receipts, forms, invoices and books, not IDs. The 2026 survey of ID-document attacks cites no study of tools like Qwen-Image-Edit, FLUX or Nano Banana on ID fields.
2. **No document benchmark uses "change nothing" controls.** BG-REAL (2026) did this for natural photos and *reports* that an AI-image detector "flags most authentic images passed through a diffusion autoencoder". Rajan et al. (ICLR 2025) and B-Free (CVPR 2025) use the same idea to *train* better detectors on natural images. The AIGDoc pilot matched the file format (JPEG quality 95) and counts autoencoder round trips as **AI-generated**. That answers "was AI involved?", which is the right question for AI-image detection. A fraud check needs a different one: "was a fact changed?". v3 asks that second question.
3. **The careful attacker is not measured.** Comparing the machine-readable zone (MRZ) with the printed fields is standard industry practice. No paper found measures how much pixel detectors add when the attacker **also fixes the MRZ**.
4. **Laundering an AI edit by re-photographing it is not covered.** AIGDoc lists "screenshots, reproduced document images" as future work. DocForge-Bench states that it does "not evaluate … physical print-scan-reprint attacks".

**Why it fits you:** it reuses your MIDV-2020 experience, your MRZ check-digit logic, v1's Shortcut Reliance Index idea and v1's leakage discipline. It is mostly *inference*, not training, so free compute is enough.

### Honest risks of going

- **The field is crowded and fast.** Idiap, SCUT, Ant Group, NTNU/Hochschule Darmstadt and Scam.ai-linked authors all published on this in 2025–2026. Someone may publish the same idea first.
- **The answer may be boring** ("detectors are fine"). That is still a publishable result if the controls are sound.
- **Mock documents only.** Results describe MIDV-2020-style documents, not real fraud.

### Kill checks (when to stop or change course)

| Check | When | Rule |
|---|---|---|
| **K1: Scooped?** | Phase 0, and again before writing | If a paper already releases modern-editor ID forgeries with "change nothing" controls, switch to **Option B** below. |
| **K2: Do the editors work?** | Phase 1 pilot | If neither open editor makes a correct, clean field edit on at least half of 50 pilot documents (OCR check plus your own visual check), keep one editor plus the classical baseline. If no editor works, stop the generative part and write the pilot up as a negative result. |
| **K3: Is the compute enough?** | Phase 1 pilot | If the measured cost says the corpus cannot be made within about 4 weeks of free quota, shrink the number of documents. Shrink the corpus, never the protocol. |
| **K4: Time box** | Week 14 (target) | Write up whatever is finished. A finished small study beats an unfinished big one. |

**Option B (fallback, about 3–4 weeks):** *replicate and audit.* Reproduce one published number on your Mac (for example TruFor on the FantasyID test set), then add the "change nothing" control that the original paper lacked. FantasyID is described by its authors as "publicly available (including commercial use)". This is the smallest version still worth doing.

**Option C (stop):** if you need a portfolio piece within weeks, not months, do not start v3. Polish the v1 story (leak found, 0.9478 retracted to 0.7351, Shortcut Reliance Index 0.1293 vs −0.0003) plus Option B.

---

## 3. Research summary (December 2026)

### 3.1 What the industry does today

Identity verification is **layered**. No single check decides.

- **Read the chip when you can.** Passports and many ID cards carry a signed chip (ICAO Doc 9303). The 2026 survey still notes that chip checks "are not available in many remote verification settings". Phones, users and documents do not always cooperate, so an image path remains as the fallback.
- **Digital wallets are arriving, slowly.** EU Regulation 2024/1183 (eIDAS 2.0) requires each member state to offer an EU Digital Identity Wallet by 24 December 2026. Euronews (September 2026) *reported* a projection that 24 of 27 states would miss that date. Regulated businesses must accept wallets in 2027.
- **Standards now name the new attacks.** NIST SP 800-63A-4 (final, July 2025) adds controls for injection attacks and forged media. CEN/TS 18099:2024 (approved 13 October 2024) covers biometric data injection attack detection. A matching ISO/IEC standard (25456) is in preparation; its status is unconfirmed. ISO/IEC 30107-3:2023 covers presentation attack testing.
- **Checks on the image path:** document liveness (is this a real card or a screen or printout?), template and security-feature checks, MRZ check digits and MRZ-versus-printed-field consistency, tamper and AI-image detection, then face match and liveness. Public competitions exist for ID-card presentation attacks (the IJCB competition reached its third edition in 2026).
- **What vendors publish** is fraud *rates*, not detector *failure analyses*. Sumsub's 2026–27 report, based on "5.8 million fraud samples", *reports* a global identity fraud rate of 1.6% and deepfake fraud growth of 31%. Treat vendor numbers as self-reported.

### 3.2 Which attacks are growing

- **AI editing of real-looking documents.** The Nano Banana Pro Aadhaar/PAN demonstration (Nov 2025). News reports say Google then restricted generating government cards in Gemini; the current status is not verified.
- **AI-made financial documents.** GPT4o-Receipt (2026) built 935 AI-generated receipts. In a 2026 study of AI-edited bank statements, three experienced loan reviewers raised edit-supported concerns in only 14 of 132 judgements (10.6%), and "no reported visual cue identified an actual edit" (*reported by* the authors, who are affiliated with a detection vendor).
- **Injection attacks** feed synthetic images straight into the app, bypassing the camera. Standards (above) and the DeepID challenge (ICCV 2025) target this.
- **Fake-ID services.** OnlyFake (404 Media, February 2024) *claimed* to use "neural networks". 404 Media could not verify that, and a quoted expert suspected templates. **Correction to v2:** do not call OnlyFake an AI service without that caveat.

### 3.3 Academic work

| Work | What it did | What it tells v3 |
|---|---|---|
| **DocTamper / DTD**, Qu et al., CVPR 2023 | 170,000 document images with copy-move, splicing and generation edits; a frequency-aware detector. | The reference benchmark for classical document tampering. |
| **DocForge-Bench**, arXiv 2603.01433 (2026) | 14 methods × 8 datasets, zero-shot. | Fixed thresholds give near-zero F1 even when AUC is moderate; tampered areas are only 0.27–4.17% of pixels. It names AI-edited documents "a critical open gap". |
| **AIForge-Doc**, arXiv 2602.20569 (2026) | 4,061 AI-inpainted receipts and forms (hosted Gemini and Ideogram APIs). | Classical and document detectors fail on AI inpainting. No IDs, no compression analysis, no cross-generator protocol. |
| **AIGDoc**, arXiv 2609.14352 (2026) | About 27K AI-generated or AI-edited document images from 13 generation methods, including Qwen-Image-Edit, FLUX Kontext and FLUX.2 Klein. | AI-image detectors lose more than 7% AUC on documents (pilot). Editing born-digital files is hardest. No IDs. Data promised "upon acceptance". |
| **FantasyID**, IJCB 2025 (Idiap) | 362 printed fantasy cards captured on 3 devices; face swaps and diffusion text edits. | High AUC but high miss rates at practical thresholds. Uses 2023-era editors. |
| **DeepID challenge**, ICCV 2025 workshop | FantasyID plus a private set of 20K real IDs. | *Reported:* the winner's F1 fell from 0.9906 on FantasyID to 0.7191 on the private set. Public-to-private generalization is the hard part. |
| **ID-document survey**, arXiv 2607.01442 (2026) | Systematic review of attacks and detectors. | "The most urgent open challenge is the absence of benchmarks that reflect real deployment conditions." Zero-shot VLMs: EER above 45%. |
| **SIDTD** (Scientific Data 2024), **IDNet** (2024) | Forged-ID datasets: MIDV-2020-based crop-and-replace and inpainting; 837,060 synthetic IDs. | Older edit types; no AI-editor controls. |
| **BG-REAL**, arXiv 2607.26232 (2026) | Natural photos, **processing-matched controls** (same processing, no semantic edit). | Direct precedent for v3's main control, but not on documents. |
| **Rajan et al.**, ICLR 2025; **B-Free**, CVPR 2025 | Train AI-image detectors on real images versus their own reconstructions. | Shows that "aligned" pairs remove shortcuts in natural images. |
| **VLM forensics**: Vidit et al. 2025; TextShield-R1 (AAAI 2026); LogicLens / DocShield (2025–26) | VLMs as tamper judges, zero-shot and fine-tuned with reinforcement learning. | Zero-shot open VLMs are weak; RL fine-tuned 7B VLMs do better but need multi-GPU training. See [§4](#4-where-vision-language-models-fit). |
| **Shortcut learning**, Geirhos et al., Nature Machine Intelligence 2020 | Framework: models solve the benchmark, not the task. | The framing for RQ1. |

### 3.4 The gap

Put together: **detectors fail on AI edits** is now known. What is not known for ID documents is **why** they succeed when they do. The key idea is simple: **"touched by AI" is not the same as "forged."** If success comes from the editor's fingerprint, it will not survive a new editor, a re-photograph, or a genuine document that went through AI processing. v3 measures exactly that with four controlled checks, on mock IDs, for free.

---

## 4. Where vision-language models fit

### What a VLM is

A **vision-language model (VLM)** takes an image plus a question in text and answers in text. GPT-4o, Gemini and Qwen3-VL are examples. Inside, a **vision encoder** turns the image into numbers, and a **language model** reasons over those numbers.

### The key fact

VLMs usually look at a **shrunken** version of the image, cut into patches. Edit traces in documents are tiny: DocForge-Bench *reports* tampered areas of 0.27–4.17% of the pixels. Those traces are often lost before the language model sees them. So VLMs are good at **meaning** (reading text, checking logic) and weak at **pixel forensics** (finding the faint marks an edit leaves).

Evidence from others: GPT-4o's average F1 on FantasyID was *reported* as 0.85 at high resolution but 0.62 at low resolution (Vidit et al.), so resolution matters. GPT-4o scored AUC 0.509, chance level, on AI-inpainted receipts (AIForge-Doc). The 2026 survey *reports* zero-shot multimodal models with EER above 45% on ID cards.

### Five different jobs, often confused

| Role | What it means | Good at it? | In VeriDoc v3 |
|---|---|---|---|
| **1. Attacker's tool** | Image editors such as Nano Banana, GPT-Image, Qwen-Image-Edit and FLUX are multimodal generative models. | Yes, unfortunately. This is why the problem is growing. | The open-weight editors E1 and E2 create the attacks ([§6.2](#62-attacks)). |
| **2. Judge** ("Is this edited?") | Ask the VLM directly. | Weak for open models, mixed for GPT-4o. | One cheap baseline arm (D5), run locally. |
| **3. Reader** | The VLM reads fields (name, dates, MRZ) and checks logic. | Good at reading; logic is better done by code when the rule is known. | The VLM or OCR reads; **code** checks ICAO check digits and MRZ consistency (D6). |
| **4. Feature extractor** | Use only the vision encoder (DINOv2/v3, SigLIP, CLIP-style) plus a small trained classifier. | Often the cheapest useful option. | Arm D4: frozen encoder plus a linear probe, trained on your Mac. |
| **5. Explainer** | Write a human-readable reason for a reviewer. | Useful, but it can invent evidence. | Out of scope for scoring; the demo shows fixed rule-based text. |

**Rule of thumb:** let VLMs **read**, let code **check rules**, let forensic models **look at pixels**, and never let a VLM **invent the evidence**.

Fine-tuning a VLM into a forensic judge (as TextShield-R1 and DocShield do) needs multi-GPU training. That is outside a free budget, so v3 does not do it.

---

## 5. Research questions and hypotheses

This is a **draft pre-registration**. Phase 3 freezes it in a timestamped commit **before** any test-set scoring. Comparisons use paired bootstrap 95% confidence intervals with 2000 resamples.

| ID | Question | Hypothesis | Refuted if |
|---|---|---|---|
| **RQ1** | **Edit or editor?** Do detectors flag genuine documents that the editor touched but did not change? | For at least one detector family (D3 or D4), the **Editor Reliance Index** is above 0, with its CI excluding 0. | The CI includes 0 for every detector. |
| **RQ2** | **Unseen editor.** Does a probe trained on one editor family catch edits from another? | Leave-one-editor-out AUC is at least 0.10 lower than same-editor AUC. | The drop is under 0.05 (0.05–0.10 is reported as inconclusive). |
| **RQ3** | **Laundering.** Does re-photographing an AI edit from a screen erase the evidence? | Recall at 5% FPR falls for every pixel detector; the MRZ check is unaffected except by OCR failures. | Some pixel detector's recall does not fall (CI excludes a drop). |
| **RQ4** | **Careful attacker.** How much do pixel detectors add once the attacker also fixes the MRZ? | Against naive edits, the MRZ check is the strongest single signal. Against careful edits, the MRZ check catches nothing by construction, and the best pixel detector's recall at 1% FPR is below 50%. | Either part fails. |
| **RQ5** | **Small local VLM.** Can a 4–8B VLM on a Mac judge edits zero-shot? | Its AUC CI includes 0.5 (chance). Its field-reading accuracy is reported as a number, with no hypothesis. | AUC CI is above 0.5. |

**Definitions:**

- **Editor Reliance Index (ERI)** = AUC(edited vs original genuine) − AUC(edited vs "change nothing" genuine). If the detector only sees the edit, both AUCs are equal and ERI ≈ 0. If it sees the editor, the second AUC falls toward 0.5 and ERI grows. This is the v3 counterpart of v1's Shortcut Reliance Index.
- **Null-edit false-alarm rate:** the share of "change nothing" genuine documents flagged at the threshold fixed on validation data. This is the interview-friendly number: *"X% of genuine documents merely passed through the AI editor were flagged as forged."* X is `NOT YET MEASURED`.

The thresholds in this table (0.05, 0.10, 50%) are draft values. Phase 3 may change them **once, with a written reason, before test scoring**, and never after.

---

## 6. Data and attacks

### 6.1 Base documents: MIDV-2020

- 1000 mock identity documents, 100 per type, 10 types: `alb_id`, `aze_passport`, `esp_id`, `est_id`, `fin_id`, `grc_passport`, `lva_passport`, `rus_internalpassport`, `srb_passport`, `svk_id` (MIDV-2020 `readme.txt`).
- Faces are artificially generated (Generated Photos). **No real personal data.**
- **Licence:** Creative Commons **Attribution-ShareAlike 2.5 Generic**, from `license.txt` on the MIDV-2020 FTP server, checked 6 December 2026. Derived images must keep the same licence and give attribution. The licence file also asks users to credit Generated Photos.
- **Files needed:** `templates.tar` (~823 MB), `scan_upright.tar` (~1.1 GB) and `photo.tar` (~4.0 GB). Sizes come from the v1 FTP listing; re-check them. Download them directly from `ftp://smartengines.com/midv-2020/dataset/`. The official La Rochelle page also offers a form-based download.
- **Trap (from v1):** every type uses the filenames `00.jpg`–`99.jpg`. Always key a document by `(type, index)`. v1's 100% leak came from keying by filename alone.
- **Two capture conditions:** templates (clean, born-digital-like) and photos (phone photos of printed documents).

### 6.2 Attacks

Each attack edits **one printed field** (date of birth, expiry date, document number or surname), using MIDV-2020's field boxes.

| ID | Editor | Licence | Notes |
|---|---|---|---|
| **E0** | Classical crop-and-replace / text rendering | your code | Baseline, similar to SIDTD and v1. |
| **E1** | **FLUX.2 [klein] 4B** (Black Forest Labs) | Apache 2.0 (the 9B version is non-commercial) | Sources disagree on memory: about 8 GB VRAM (GitHub README) vs about 13 GB (blog/model card). A community 4-bit MLX build is listed at about 4.3 GB. Measure in the pilot. |
| **E2** | A second, independent family: **LongCat-Image-Edit** (Meituan, ~6B transformer; Apache 2.0 per its model card, verify) **or** **Qwen-Image-Edit-2511** (Alibaba, ~20B; Apache 2.0) | Apache 2.0 | The pilot picks whichever runs on a free T4 or P100 with acceptable quality. Qwen-Image-Edit at 20B probably needs a GGUF quantization and a separate text encoder. |

**Not used:** hosted editing APIs (Gemini, GPT-Image, Seedream and others). They cost money, the providers' usage policies prohibit fraud-related generation, and results are not reproducible when models change behind the API.

**Two attacker profiles** (MRZ-bearing passport types only). *Measured in Phase 0* (`results/midv_inventory.json`): four template types (aze, grc, lva, srb passports) carry MRZ text in their labels, all with valid check digits; ID cards and the Russian internal passport have no MRZ label. This corrects a v1 note that said the labels had empty `mrz_lines`. A few genuine templates print a date that disagrees with their own MRZ (listed under `mrz_printed_conflicts`). They stay in the evaluation as originals, because they set D6's false-alarm floor.

- **Naive:** edits the printed field only. The MRZ still holds the old value.
- **Careful:** edits the printed field **and** re-renders the MRZ line with the new value and recomputed ICAO check digits. The pilot decides whether the editor or classical OCR-B rendering does the MRZ part.

**Edit quality gate.** An edit counts only if (a) OCR reads the new value in the target box, (b) OCR finds the other fields unchanged, and (c) you pass it in a visual audit of a random 10% (at least 50 images per editor). Failed edits are logged, not hidden. **The pass rate per editor is itself a result.**

### 6.3 Controls: the core of v3

For every source document and every editor:

| ID | Control | What it tests |
|---|---|---|
| **C0** | Original genuine document | The usual negative class. |
| **C1** | **"Change nothing" edit:** same editor, same settings, instruction to keep the image identical | Does the detector flag the *editor*? |
| **C2** | **Autoencoder round trip:** encode and decode with the editor's own autoencoder, no denoising (the Rajan et al. idea) | Does the detector flag the editor's *decoder* fingerprint? |
| **C3** | Classical re-render for E0: cut the original text and paste it back unchanged | Same question for the classical attack. |

**One save pipeline for everything.** MIDV-2020 originals are JPEG; editors output PNG or raw arrays. If the classes differ in file format, size or JPEG quality, a detector can win without looking at content. So **every** image (C0–C3 and all edits) is re-saved through one identical function (same resolution and JPEG quality). A test asserts this. A metadata-only probe must score near chance; v1's metadata-only probe scored 0.5247.

### 6.4 Re-photographing (laundering)

- **Simulated:** screen moiré, print-scan blur, resizing and recompression, applied equally to all classes.
- **Real, small:** show images on the Mac screen and photograph them with a phone (target about 100 genuine and 100 edited, same procedure for both). This is free and real. v1 showed that synthetic capture effects do not replace real captures (doc-type accuracy on real photos: 0.1888 with templates-only training vs 0.9441 after training on real photos and scans, v1).

### 6.5 Splits and leakage

- Group by **source document** `(type, index)`. The original, its controls and its edits always land in the **same** split.
- Splits use `sha256(seed:type:index)` hash buckets, as in v1.
- **Assertions** (CI tests): no file path, no SHA-256 and no near-duplicate perceptual hash appears in more than one split. The test must also **fail** on a deliberately leaky split (a mutation test), so you know the test can catch a leak.
- Folds: leave-one-editor-out; optionally leave-one-document-type-out.

### 6.6 Size

- **Pilot:** 50 source documents (5 per type).
- **Target:** about 600 source documents (60 per type). Each produces roughly 8–10 images (original, controls, naive and careful edits, capture variants), so about 5,000–6,000 images (*estimate*).
- The final number is chosen from the **measured** pilot cost (K3).

### 6.7 DocTamper (optional, and only if your access terms cover you)

**v3 does not depend on DocTamper.** Its only possible use is a **harness check**: reproduce one published DocTamper-test number for a DocTamper-trained detector (for example ADCD-Net), to prove your evaluation code is right.

**Compliance flag, found during this research.** The official DocTamper GitHub README says the dataset is "only available for non-commercial use", is "currently licensed to universities and research institutions", and that an applicant "must be a full-time employee of a university or research institute". Your access was granted on 2026-08-23. **Re-read that email.** If its terms do not clearly cover your current status and this use, do not use DocTamper. If they do:

- Use it only on your Mac. Never upload it to Kaggle, Colab, Hugging Face or GitHub.
- Publish aggregate numbers only. No images, crops or heatmaps.
- Keep the password in email only.
- Do not mix it with other data. Cite Qu et al., CVPR 2023.
- If you join a company, stop using it unless the terms say otherwise.

### 6.8 Other public data (optional)

- **FantasyID** (Idiap): for Option B. The paper calls it publicly available "(including commercial use)"; the DeepID site says the majority is CC BY 4.0. Check the actual download terms.
- **SIDTD:** MIDV-2020-based forgeries. Useful as an extra classical test set.
- **AIForge-Doc / AIGDoc**, if their data is released: a stretch goal is to **audit** them, for example with a metadata-only probe and a format check.

---

## 7. Detectors (the arms)

Every arm sees the same validation split for thresholds and the same frozen test set.

| Arm | What | Licence / terms | Runs on |
|---|---|---|---|
| **D1** | **TruFor**, a general image-forensics model | GRIP-UNINA: "informational and nonprofit purposes" | Kaggle GPU; Mac if it runs acceptably |
| **D2** | **ADCD-Net** (ICCV 2025), a document-specific model trained on DocTamper | MIT. Expects JPEG input with DocTamper-style quality tables, so all inputs are JPEG. | Kaggle GPU |
| **D3** | **B-Free** (CVPR 2025), an AI-generated-image detector | GRIP-UNINA nonprofit terms. Works on 504×504 crops. | Kaggle GPU or Mac |
| **D4** | **Frozen encoder + logistic regression** (DINOv2-B or SigLIP 2; DINOv3 has a custom Meta licence), trained by you | Check each encoder's licence in Phase 0 | Mac (MPS), 3 seeds |
| **D5** | **VLM judge:** Qwen3-VL-4B or -8B Instruct, 4-bit MLX, one fixed prompt; score = probability of the "edited" answer token | Check the model licence in Phase 0 | Mac (MLX) |
| **D6** | **Deterministic checks:** ICAO 9303 check digits plus MRZ-vs-printed comparison on the three checksum-protected fields (document number, date of birth, expiry), as in v1 ADR-18. Fields are read by OCR and by the VLM, and the two are compared. | Your code | Mac CPU |

**Decision view:** a simple "flag if any arm fires" rule at a fixed total false-alarm budget (for example 5%) shows what the arms achieve together. This keeps v1's decision-level spirit without building a product.

**Do not run all of DocForge-Bench.** Its README says it needs "one NVIDIA GPU with at least 24 GB of memory". Reuse its MIT-licensed code to load D1 and D2 only.

---

## 8. Evaluation protocol

### 8.1 The four checks anyone can run on their detector

1. **Change-nothing check:** score genuine documents after a "change nothing" edit and an autoencoder round trip. Report the null-edit false-alarm rate and the ERI.
2. **Unseen-editor check:** train or calibrate on one editor, test on another.
3. **Re-photograph check:** score again after screen recapture (simulated and real).
4. **Careful-attacker check:** compare naive edits (MRZ left stale) with careful edits (MRZ fixed).

### 8.2 Protocols

| Protocol | Positives | Negatives |
|---|---|---|
| P1: in-editor | edits by editor *k* | originals (C0) |
| P2: null-edit controlled | edits by editor *k* | C1 and C2 of editor *k* |
| P3: leave-one-editor-out (D4 only) | edits by the held-out editor | C0 and the held-out editor's C1 |
| P4: laundering | re-photographed edits | re-photographed originals |
| P5: naive vs careful | naive edits / careful edits | originals |
| P6: cross-capture | photos | photos, with the probe trained on templates |

### 8.3 Metrics

- **Recall at 1% and at 5% FPR.** Thresholds come from validation only and are applied once to test.
- **AUC** with paired bootstrap 95% CI. Never reported alone.
- **ERI** and **null-edit false-alarm rate** (RQ1).
- **Edit pass rate** per editor; **field-read accuracy** for OCR and for the VLM.
- **Sanity probes**, which must sit at chance: metadata-only probe, shuffled-label run, random-score detector. These are run as unit tests, not as results.

### 8.4 Statistical discipline (kept from v2)

- Pre-registration commit before any test scoring.
- The test set is frozen with a checksum manifest and scored **once per arm**.
- At least 3 seeds for every trained arm; report mean and spread.
- Negative and null results are reported as prominently as positive ones.

---

## 9. Compute plan: MacBook M4 16 GB plus free tiers

### 9.1 The principle

- **Mac:** anything small, private or under licence restrictions, plus all analysis.
- **Kaggle:** GPU-heavy batch jobs (editing, heavier detectors).
- **Colab free:** backup when the Kaggle quota is used up.
- **Hugging Face:** hosting the dataset and the demo.
- **GitHub:** code, CI tests and the metric gate.

Every cloud job is one script, `run_shard.py --shard i/N`. It is **idempotent**: a re-run skips finished items. Each shard writes its outputs plus a small manifest (inputs, hashes, model version, seconds per image). A killed session loses at most one shard.

### 9.2 Which step runs where

| Step | Where | Why | Rough need (*estimate*, measure in pilot) |
|---|---|---|---|
| Download MIDV-2020 templates | Mac | one-time | templates.tar is 0.8 GB (measured); scans/photos/clips only if a later phase needs them |
| Field boxes, MRZ parsing, careful-attacker MRZ | Mac CPU | pure Python | under 1 GB RAM |
| Pilot edits (E1) | Mac (MLX 4-bit build) or Kaggle | check quality before spending quota | community-reported ~4.3 GB for the 4-bit model |
| Full edits E1 and E2, plus C1 and C2 controls | **Kaggle** (P100 or 2×T4) | needs a GPU for volume | E1: 8–13 GB VRAM (sources disagree); E2: pilot decides |
| Simulated re-photograph | Mac CPU | simple image operations | small |
| Real re-photograph set | Mac screen + your phone | free and real | about 1–2 hours of manual work |
| D1–D3 inference | Kaggle GPU (Mac if fast enough) | research-only weights; GPU is faster | pilot decides |
| D4 features + probe | Mac MPS | small encoders; sklearn | a few GB RAM |
| D5 VLM judge | Mac MLX | free, private, no API | an 8B model at 4-bit should fit in 16 GB; confirm peak memory in pilot |
| D6 OCR + MRZ checks | Mac CPU | deterministic | small |
| DocTamper harness check (optional) | **Mac only** | licence terms | disk `NOT YET MEASURED` |
| Statistics, figures, report | Mac | | small |
| Unit tests, leakage tests, metric gate, 20-image smoke test | GitHub Actions | free on public repos | CPU only |
| Dataset hosting | Hugging Face dataset repo (public) | free | ~10–20 GB (*estimate*) |
| Demo | HF Static Space or GitHub Pages, running in the browser | free, private by design | small ONNX model |

### 9.3 Mac limits: memory and disk

- **16 GB unified memory** is shared by CPU, GPU and the operating system. Load **one large model at a time**. Use 4-bit MLX models for the VLM and the pilot editor. Close heavy apps during runs. Log peak memory for every job (for example with `/usr/bin/time -l`).
- **Disk budget** (*estimate*): the Mac had about 97 GB free when Phase 0 started, so the project must stay **under 40 GB**. MIDV templates 0.8 GB (measured), generated corpus under 10 GB, model weights under 15 GB (4-bit builds only; delete full-precision originals after conversion), Python environments and caches about 8 GB, DocTamper `NOT YET MEASURED`. Larger runs go to Kaggle.
- Put every cache (Hugging Face, pip, MLX) inside the project's `.cache/` and provide `make clean-cache`. v1 grew to about 19 GB, including a 2.3 GB cache.

### 9.4 Kaggle (official docs, read 6 Dec 2026)

- GPU: "1 Nvidia Tesla P100" or "2 Nvidia Tesla T4"; 29 GB RAM in GPU sessions.
- "12 hours execution time for CPU and GPU notebook sessions".
- "20 Gigabytes of auto-saved disk space (/kaggle/working)".
- Interactive sessions end after 20 minutes idle. Use **Save & Run All** for long batch jobs.
- The weekly GPU quota is shown in your account settings. Third-party guides say about 30 hours a week; check yours.
- Upload your MIDV-2020 working subset as a **private Kaggle dataset**. CC BY-SA allows this; keep the attribution file inside it.
- P100 and T4 lack fast bfloat16, so run editors in float16 or quantized form. Test this in the pilot.

### 9.5 Colab free (official FAQ)

- Free notebooks "can run for at most 12 hours". Usage limits are not published and "sometimes fluctuate". Users usually get a T4, with no guarantee.
- Run the same shard script and write shards to Google Drive.

### 9.6 Hugging Face (official docs, read 6 Dec 2026)

- **Dataset:** public storage is "best-effort"; free accounts get 100 GB of private storage.
- **Demo, important change:** Gradio and Docker Spaces on CPU now "require a paid plan to create" (PRO, $9/month). Free accounts in good standing (verified email, account older than 30 days) can host up to 2 **ZeroGPU** Gradio Spaces. Visitors get a small daily GPU quota (free account: 5 minutes; not logged in: 2 minutes). **Static Spaces are free for everyone.**
- **Plan:** a **static demo** that runs the D4 probe (exported to ONNX) and the MRZ checks **in the visitor's browser**. It costs nothing, and uploaded images never leave the user's computer. A ZeroGPU Space is an optional second demo.

### 9.7 GitHub

- Standard GitHub-hosted runners are free on public repositories.
- Git LFS is free up to 10 GiB storage and 10 GiB bandwidth. Avoid LFS: keep data on Hugging Face and commit only manifests.

### 9.8 GPU-hour budget: how to calculate it

`GPU-hours = images × seconds per image ÷ 3600`, summed over editors and controls.

*Worked example only, not a measurement:* if one edit took 20 seconds, 4,000 images would take about 22 GPU-hours, which is under one week of a ~30-hour Kaggle quota. The pilot measures real seconds per image and memory; Phase 1 then fixes the corpus size.

### 9.9 When a free quota runs out (in this order)

1. **Resume, don't restart:** shards make interrupted jobs cheap.
2. **Switch platform:** run the same shard script on Colab.
3. **Wait for the weekly Kaggle reset** while doing Mac-side work (D4–D6, analysis, writing).
4. **Shrink the corpus, not the protocol:** fewer source documents, never fewer controls. Record the reduced size in the report.
5. **Mac fallback** for E1 with the 4-bit MLX build: slower, but private and free.
6. **Pay only as a last resort** (next section).

### 9.10 Money

**Nothing in this plan needs money.** Only two optional costs could make sense:

- **Hugging Face PRO ($9/month)**, only if you want a CPU Gradio demo instead of the free static demo. Not needed.
- **A few hours of a rented GPU**, only if both open editors fail on T4/P100 and E2 is essential. Decide after the pilot, check the current price, and record any spend in the compute log.

**Never** pay for hosted image-editing APIs in this project.

---

## 10. Building with AI tools without fooling yourself

AI coding assistants make you fast. They also produce confident wrong numbers, invented citations and tests that bless bugs. v1 saw all three. These habits are what a careful senior engineer does.

1. **Numbers come only from artifacts.** Scripts write `results/*.json`; `scripts/render_tables.py` builds every table in the README and report. CI fails if a number in the text has no matching JSON value (v1's metric gate). Never paste a number from a chat window, including this one.
2. **Citations are leads, not facts.** Keep `docs/references.yaml` with the URL, what you checked, the date and who checked. This plan found real errors this way ([Appendix B](#appendix-b--sources-and-verification-status)): a wrong paper title, an overstated news claim, a licence confirmed only from the dataset's own `license.txt`, and a DocTamper eligibility rule.
3. **Write leakage tests before training,** and prove they can fail with a deliberately leaky split.
4. **Reproduce a known number first.** Before trusting your pipeline, reproduce one published result, such as FantasyID's reported TruFor AUC on its test set. If you cannot, assume your harness is wrong until you find out why, and write the mismatch down.
5. **Pilot 50 end to end before scaling,** and look at the images yourself (v1's 50-sample visual audit per attack).
6. **Sanity probes are unit tests:** metadata-only probe, shuffled labels and a random detector must all score near chance in your pipeline.
7. **Freeze the test set.** A checksum manifest, a scoring script that logs every access, and one scoring run per arm after the pre-registration commit.
8. **AI-written tests can encode bugs.** v1 had a test whose comment explained why a signal "didn't matter"; it was documenting the bug. Read every assertion.
9. **One phase per session, small diffs, and you read every diff.** Then ask a fresh AI session, with only this plan and the diff, to look for test-data leaks or unbacked claims.
10. **Ask the AI to attack the result:** "give three ways this number could be wrong." Then check each one yourself.
11. **Log everything per run:** config, seed, git commit, data-manifest hash, model version, hardware, peak memory, seconds per image.
12. **Licences and data terms are read by you,** from the source, not from an AI summary.
13. **No personal data in prompts or logs.** Mock documents only. Never put your own real ID into any tool.

---

## 11. Plan and milestones

Durations are targets for part-time work. A phase ends only when its exit criterion is met.

| Phase | Weeks | Work | Exit criterion |
|---|---|---|---|
| **0. Foundations** | 1 | Literature re-check (K1); `references.yaml`; repo skeleton; CI with leakage tests, metric gate and sanity probes; download MIDV-2020; check model licences | K1 passed or Option B chosen; CI green; a leaky-split mutation test fails as it should |
| **1. Pilot** | 2–3 | 50 source documents × E0/E1/E2 × controls; edit quality gate; measure seconds per image and peak memory; harness check (reproduce one published number) | K2 and K3 decided; corpus size fixed; harness check passed or mismatch documented |
| **2. Corpus** | 4–6 | Full generation on Kaggle/Colab; capture chain; real re-photograph set; manifests; visual audit | Manifests hash-pinned; leakage tests pass; audit passed |
| **3. Detectors on validation** | 6–8 | D1–D6 on validation only; thresholds; final pre-registration commit | Timestamped pre-registration exists **before** any test scoring |
| **4. Test scoring** | 9 | Score the test set once per arm, all protocols | One logged run per arm; no reruns |
| **5. Analysis** | 10–11 | CIs, figures, error gallery (mock documents only) | Every number regenerated by `make reproduce` |
| **6. Release** | 12–14 | Technical report, dataset card, HF dataset, static demo, README, 3-minute video | Clean-machine `make reproduce` works; K4 time box respected |

Working rule from v1: **one phase at a time.** Do not ask an AI to generate the whole system in one pass.

---

## 12. Deliverables, and what they let you say

**Deliverables:** public repository; HF dataset with a dataset card (licence CC BY-SA 2.5, attribution, intended use, limitations); technical report (6–8 pages, arXiv-style); static browser demo; short blog post on the main finding.

**True today, before v3 runs:**

- Found 100% train/test leakage in my own evaluation and retracted the headline AUC from 0.9478 to 0.7351 (v1, 441 clean / 441 forged through the full API).
- Measured shortcut reliance: supervised SRI 0.1293 vs one-class −0.0003 (v1, leave-one-attack-out).
- Rejected INT8 quantization because FPR rose from 1.36% to 2.95% (v1).

**After v3 (fill in only from artifacts):**

- "Built a shortcut-controlled stress test for AI-edited identity documents, with 'change nothing' controls, leave-one-editor-out folds, re-photograph laundering and a careful-attacker MRZ protocol."
- "Showed that `NOT YET MEASURED`% of genuine documents merely passed through an AI editor were flagged as forged by [detector] at a 1% FPR threshold."
- "Showed that MRZ consistency checks caught `NOT YET MEASURED`% of naive AI edits and, by construction, none of the careful ones; the best pixel detector caught `NOT YET MEASURED`% of careful edits at 1% FPR."

**Do not claim:** state of the art, production readiness, real-fraud accuracy, liveness, face matching, or any number without its JSON artifact.

---

## 13. Responsible research and licences

| Item | Terms | What v3 does |
|---|---|---|
| MIDV-2020 | CC BY-SA 2.5 Generic; credit Generated Photos | Derived dataset released under the same licence, with attribution |
| FLUX.2 [klein] 4B, Qwen-Image-Edit-2511 | Apache 2.0 | Weights not redistributed; configs and seeds published |
| LongCat-Image-Edit | Apache 2.0 per model card (verify) | Same |
| TruFor, B-Free | GRIP-UNINA nonprofit terms | Research use only; never in a commercial product |
| ADCD-Net, DocForge-Bench code | MIT | Normal reuse with notice |
| DINOv3 | Custom Meta "DINOv3 License" | Read it before use; prefer an Apache-licensed encoder if unclear |
| DocTamper | Non-commercial; university and research-institute applicants (README) | Optional; Mac only; aggregates only; only if your grant covers you |
| FantasyID | "Publicly available (including commercial use)" (paper) | Option B only; check the download terms |

**Dual use.** The project creates edited mock IDs. To limit harm:

- Only mock documents of fictional people with generated faces. **Never real IDs**, including your own; forging real government IDs is a crime.
- Release the **dataset and evaluation code**. Do not release an easy "edit any ID" tool or user interface. The editing configs are published for reproducibility; they use public models and add little capability.
- No hosted APIs for forging (provider usage policies).
- The README and report say on their first screen: not a fraud gate, not certified, not trained on real fraud.

**Privacy.** The demo processes images in the browser and stores nothing. If anything ever handles real users' data: India's DPDP Rules were notified in November 2025, with obligations phased in over about 18 months; GDPR applies in the EU.

---

## 14. Risks

| Risk | Response |
|---|---|
| Someone publishes the same idea first | K1 checks at Phase 0 and before writing. Option B (replicate and audit) still yields a solid result. |
| Open editors cannot make clean field edits | K2: one editor plus classical, or a negative-result write-up. The pass rate is itself a finding. |
| Free GPU quota too small | Shards, Colab, weekly reset, a smaller corpus; record the reduced size. |
| Detectors are near chance everywhere, so ERI is uninformative | Report it: if a detector cannot separate edits from originals, the control question is moot for it. RQ4 still stands. |
| OCR errors make the MRZ check noisy | Report OCR and VLM field-read accuracy separately; v1 needed checksum-gated character repair. |
| DocTamper terms do not cover you | Skip it. Nothing depends on it. |
| A wrong number reaches the README | CI metric gate; numbers come only from JSON. |
| Scope creep back into a product | Anything not serving RQ1–RQ5 needs a written ADR naming the question it serves. |

---

## 15. Non-negotiables

1. No fabricated metrics. `NOT YET MEASURED` until measured. A number without an artifact is a retraction waiting to happen.
2. Split by **source document**, and assert path, content-hash and perceptual-hash disjointness.
3. Report operating-point metrics (recall at fixed FPR), not just AUC.
4. **Every positive class has a processing-matched negative** (a "change nothing" control).
5. **All classes go through one identical save pipeline.**
6. Hypotheses are committed before the test set is scored; the test set is scored once.
7. Reproduce one known published number before trusting the harness.
8. Publish negative results.
9. External datasets and model weights are used exactly as their terms allow.
10. No real personal data, anywhere, ever.
11. Every non-obvious choice gets a short ADR, including reversed ones.
12. One phase at a time.

---

## Appendix A — v1 results that survived audit

Quoted from the v1 archive §9 (kept by the author; not in the public repository). Measured July–August 2026 on an Apple M4 laptop unless noted. **The artifacts were deleted with the v1 tree; re-measure before citing as current.**

| Metric | Value | Protocol |
|---|---|---|
| Doc-type macro-F1 | 0.9794 | MobileNetV3-Small, 10 MIDV types, identity-grouped, n_test = 429 |
| Doc-type accuracy on real photos | 0.9441 | Held-out `photo.tar`; templates-only model was 0.1888 |
| Classical path latency, real 1280×960 | p50 14.7 / p99 18.3 ms | No ML |
| Served request with tamper | p50 ~190 ms | Full HTTP, one user, median of 3 runs |
| Tamper ROC-AUC, deployed | 0.7351 | 441 clean / 441 forged, zero test files in train |
| Fraud caught / false rejects | 132/441 (29.9%) / 16/441 (3.6%) | Calibrated operating point |
| Decisions on 882 test documents | 665 APPROVE / 69 REVIEW / 148 REJECT | After the decision-floor fix |
| Best tamper arm | 0.7461 | RGB only, val-selected, tested once |
| Thresholds | 0.9354 / 0.7514 | 1% / 5% FPR on validation |
| Leave-one-attack-out mean AUC | 0.6090 | 4/9 attacks ≈ chance |
| SRI supervised / one-class | 0.1293 / −0.0003 | Pooled AUC − unseen-attack AUC |
| One-class pooled AUC | 0.6216 | Supervised better pooled by 0.1168, CI excludes 0 |
| Synthetic → real / real → synthetic | 0.5057 / 0.6510 | |
| Blind-patch probe | 0.4874 | Crops with no tampered pixels |
| Metadata-only probe | 0.5247 | File container cannot separate clean/forged |
| ONNX FP32 tamper scoring | 22.229 → 11.829 ms p50 | Bit-exact vs torch CPU |
| INT8 | not deployed | FPR 1.36% → 2.95% |
| KIE macro-F1 vs positional baseline | 0.9944 vs 0.9771 | Model adds only +0.0173 |
| Face impostor FAR @ 0.40 | 0.0486 | 7140 pairs; TAR **not published** (degenerate genuine pairs) |
| Docker image | ~305 MB | Smoke-tested on one laptop |

**Withdrawn, never to be revived:** deployed AUC 0.9478; 75.6% catch at 0% FP; all-signals AUC 0.9943; load-test p50 73 ms / 18.6 RPS and "3.2×"; KIE 92.4% F1; INT8 p99 340 → 85 ms; "Docker done" before any build.

**v1 lessons that shaped v3:** identity-grouped splits are not enough (assert paths and hashes); a reason code that cannot move a decision is a silent bug; train/serve skew destroys forensic numbers (one JPEG re-encode moved 9.3% of decisions); real captures beat augmentation; distrust a test whose comment explains a signal away; read artifacts against each other.

---

## Appendix B — Sources and verification status

✅ = read at the primary source on 6 Dec 2026 (by this research session, partly through web-fetch summaries of long pages). ⚠️ = secondary source, a truncated page, or a figure needing a re-check before citing. Re-verify everything before it goes into the report; this table is a starting point, not a citation list.

### B.1 Corrections to v2 §6

| v2 item | Correct reference | Status / correction |
|---|---|---|
| Qu et al., CVPR 2023 | "Towards Robust Tampered Text Detection in Document Image: **New Dataset and New Solution**", CVPR 2023, DOI 10.1109/CVPR52729.2023.00575 | ✅ Full title added. 170,000 images. |
| Geirhos et al. | "Shortcut Learning in Deep Neural Networks", Nature Machine Intelligence (2020), DOI 10.1038/s42256-020-00257-z; arXiv 2004.07780 | ✅ |
| Rössler et al. | "FaceForensics++: Learning to Detect Manipulated Facial Images", ICCV 2019 | ✅ |
| Ojha et al. | "Towards Universal Fake Image Detectors that Generalize Across Generative Models", CVPR 2023 | ✅ |
| "Roth et al., *PatchCore*" | **"Towards Total Recall in Industrial Anomaly Detection"**, CVPR 2022 (PatchCore is the method name) | ✅ Title corrected |
| "Recent VLM forensics work" | Replaced by specific papers (B.2) | ✅ |
| Bulatov et al., MIDV-2020 | "MIDV-2020: A Comprehensive Benchmark Dataset for Identity Document Analysis", Computer Optics 46(2):252–270, 2022; arXiv 2107.00396 | ✅ Licence CC BY-SA 2.5 Generic confirmed from FTP `license.txt` (not stated on the arXiv or La Rochelle pages) |
| "AI-generated fake ID services, 2024 press" | 404 Media on OnlyFake, Feb 2024 | ⚠️ **Corrected:** the AI claim was unverified and disputed. Use the Nano Banana Pro Aadhaar/PAN case (Nov 2025) instead, with a news source. |
| Injection attacks | CEN/TS 18099:2024 (approved 13 Oct 2024); ISO/IEC 25456 in preparation; NIST SP 800-63A-4 (July 2025) | ✅ CEN (standards-store preview), NIST (CSRC). ⚠️ ISO/IEC 25456 status unconfirmed |
| Chip and wallets | ICAO Doc 9303; Regulation (EU) 2024/1183 | ⚠️ ICAO site blocked automated reading; the edition was not re-verified. ✅ Regulation in force 20 May 2024; wallet deadline 24 Dec 2026 (press and Commission pages) |
| Liveness certification | ISO/IEC 30107-3:2023, edition 2 | ✅ (iso.org). iBeta not re-checked; not needed for v3 |
| Privacy law | GDPR; India DPDP Act 2023; DPDP Rules notified Nov 2025, phased over ~18 months | ✅ PIB and law-firm summaries; ⚠️ the exact day (13 or 14 Nov) differs between sources |

### B.2 Sources used in this plan

| Source | Link | Status |
|---|---|---|
| DocForge-Bench | https://arxiv.org/abs/2603.01433 | ✅ abstract, the 0.27–4.17% figure and the print-scan exclusion (quotes checked in the v3 HTML); ⚠️ per-dataset numbers from a summary |
| AIForge-Doc | https://arxiv.org/abs/2602.20569 | ✅ |
| AIGDoc | https://arxiv.org/abs/2609.14352 | ✅ abstract, pilot design (VAE round trips counted as generated; JPEG q95) and future-work quote; ⚠️ main-benchmark numbers from a summary |
| ID-document survey (Das, C, Ramachandra) | https://arxiv.org/abs/2607.01442 | ✅ front sections, reference list and the quotes used here; ⚠️ §5–7 numbers from a summary |
| FantasyID | https://arxiv.org/abs/2507.20808 | ✅ HTML v1 |
| DeepID challenge (ICCV 2025 workshop) | https://deepid-iccv.github.io | ✅ challenge site; the paper page was blocked |
| Vidit et al., "Detecting Text Manipulation in Images using VLMs" | https://arxiv.org/abs/2509.10278 | ✅ |
| TextShield-R1 | https://arxiv.org/abs/2602.19828 | ✅ |
| LogicLens / DocShield (same group) | https://arxiv.org/abs/2512.21482, https://arxiv.org/abs/2604.02694 | ✅ |
| "Can multimodal (reasoning) LLMs detect document manipulation?" | https://arxiv.org/abs/2508.11021 | ✅ |
| GPT4o-Receipt | https://arxiv.org/abs/2603.11442 | ✅ abstract; ⚠️ model table from a summary |
| AI-edited bank statements, human study | https://arxiv.org/abs/2610.30758 | ✅ |
| BG-REAL (processing-matched controls) | https://arxiv.org/abs/2607.26232 | ✅ abstract; ⚠️ control-specific numbers from a summary |
| Rajan et al., aligned datasets | https://arxiv.org/abs/2410.11835 (ICLR 2025 poster, OpenReview) | ✅ |
| B-Free | https://arxiv.org/abs/2412.17671 (CVPR 2025) | ✅ |
| SIDTD | https://arxiv.org/abs/2401.01858 (Scientific Data 2024) | ⚠️ secondary snippets |
| IDNet | https://arxiv.org/abs/2408.01690 | ⚠️ abstract snippet |
| Tapia & Busch, foundation models for ID PAD | https://arxiv.org/abs/2506.05263 | ⚠️ via the survey |
| IJCB 2026 PAD-ID competition | https://arxiv.org/abs/2607.15734 | ✅ abstract only |
| Sumsub Identity Fraud Report 2026–2027 | https://sumsub.com/identity-fraud-report-2026/ | ✅ vendor self-report |
| Entrust Identity Fraud Report | entrust.com | ⚠️ pages blocked automated reading; **not quoted** |
| Nano Banana Pro Aadhaar/PAN demonstration | https://oecd.ai/en/incidents/2025-11-25-423c ; Deccan Herald | ⚠️ news |
| OnlyFake | https://www.404media.co/inside-the-underground-site-where-ai-neural-networks-churns-out-fake-ids-onlyfake/ | ⚠️ news; claims disputed |
| EUDI wallet status | https://www.euronews.com/2026/09/16/eu-digital-wallet-24-of-27-members-will-miss-the-deadline | ⚠️ press |
| NIST SP 800-63A-4 | https://csrc.nist.gov/pubs/sp/800/63/a/4/final | ✅ |
| CEN/TS 18099:2024 | https://standards.iteh.ai/catalog/standards/cen/43336798-87a4-49d1-9a0b-4e74c73345a7/cen-ts-18099-2024 | ✅ preview |
| ISO/IEC 30107-3:2023 | https://www.iso.org/standard/79520.html | ✅ |
| DocTamper repository and terms | https://github.com/qcf-568/DocTamper | ✅ README |
| TruFor, B-Free, ADCD-Net, DocForge-Bench code | github.com/grip-unina/TruFor, github.com/grip-unina/B-Free, github.com/KahimWong/ADCD-Net, github.com/BensonRen/document_forgery_benchmark | ✅ READMEs; ⚠️ full TruFor/B-Free `LICENSE.txt` not read |
| DINOv3 licence and sizes | https://github.com/facebookresearch/dinov3 | ✅ |
| FLUX.2 [klein] licences | https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence | ✅; ⚠️ VRAM figures conflict |
| Qwen-Image-Edit-2511 | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 | ✅ licence metadata; ⚠️ parameter count from secondary sources |
| LongCat-Image-Edit | https://arxiv.org/abs/2512.07584 | ⚠️ size and licence from secondary sources |
| Qwen3-VL MLX builds | https://huggingface.co/collections/mlx-community/qwen3-vl | ✅ the builds exist; memory not stated |
| Kaggle notebook limits | https://www.kaggle.com/docs/notebooks | ✅ (weekly hours not stated there) |
| Colab FAQ | https://research.google.com/colaboratory/faq.html | ✅ |
| Hugging Face pricing, Spaces, ZeroGPU, storage | https://huggingface.co/pricing, https://huggingface.co/docs/hub/spaces-overview, https://huggingface.co/docs/hub/spaces-zerogpu, https://huggingface.co/docs/hub/storage-limits | ✅ |
| GitHub Actions and LFS | https://docs.github.com/en/billing/concepts/product-billing/github-actions, https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-storage-and-bandwidth-usage | ✅ |
| MIDV-2020 licence and readme | `ftp://smartengines.com/midv-2020/license.txt`, `readme.txt` | ✅ |

---

## Appendix C — What changed from v2, and why

| v2 | v3 | Reason |
|---|---|---|
| Six arms, six RQs, a full API testbed | Six light arms (mostly inference), five RQs, no API | 2026 papers answered several v2 questions; free compute favours inference |
| DocTamper cross-dataset as the most important RQ | DocTamper optional, harness check only | DocForge-Bench did cross-dataset zero-shot; the README restricts eligibility |
| A new 9-attack classical corpus | One classical baseline plus two open AI editors | SIDTD and v1 cover classical; AI editors are where the threat grows |
| Shortcut Reliance Index (leave-one-attack-out) | Adds the Editor Reliance Index with "change nothing" controls | A more direct test of "the forgery or the forger" |
| A zero-shot VLM as a peer arm | VLM as a cheap judge plus a field reader; explained in §4 | Evidence shows open VLMs are weak at pixel forensics but good at reading |
| No compute plan | A Mac / Kaggle / Colab / HF / GitHub plan with a quota playbook | Constraint: free only, M4 16 GB |
