# Batch 2.1 · recorded video evaluation

**RT-DETRv2 R50 ran on CUDA.** This is a development check on four short video excerpts. Review all alerts manually. The detector missed a visible collision and scored ordinary traffic above the nighttime incident. There are no independent frame-level annotations or verified training/test separation. No accuracy, precision, recall or F1 was computed.

## Recorded results

The input comprised 680 frames per method. The fixed detector threshold was 0.50. A candidate required repeated accident-class detections spanning at least 0.5 s, with a maximum gap of 1 s on these clips. Scores below threshold were retained in real_inference_results.csv as the maximum raw sigmoid accident query score. An empty motion score means unavailable.

| Recording | Frames | Peak | Positive frames | Candidate times (s) | Compute FPS | Processing (s) |
|---|---:|---:|---:|---|---:|---:|
| EGM intersection, first 9 s | 90 | 0.771 | 4 | 5.4 | 13.50 | 8.991 |
| RoundaboutHD 02, first 10 s | 150 | 0.874 | 22 | 1.0, 9.4 | 8.74 | 30.328 |
| Kranj stopped traffic, first 14 s | 140 | 0.216 | 0 | none | 15.16 | 9.643 |
| Highway queue, first 30 s | 300 | 0.916 | 43 | 7.8, 17.6, 27.1, 29.1 | 14.00 | 25.827 |

Detector time was 54.487 s (12.48 frames/s including preprocessing, decoding and review logic). Overall processing took 74.789 s (9.09 frames/s including frame reads, context loading and evidence capture). Model initialization and footage preparation are excluded. Timing depends on concurrent workloads. The smaller RT-DETR R18 produced zero candidates for the same excerpts. See r18_samples.csv and r18_summary.json.

Visual review of the intersection found an apparent impact around 4 s. Detections at 4.6, 4.7, 4.8 and 5.4 s produced one review record 0.8 s after the first hit. The trigger score was 0.688. Both normal roundabout candidates were false alarms. The highway clip shows an apparent rear-end event near 22 s. No positive frame was produced between 20 and 25 s. Four other candidates fell outside that event, including detections before the queue and after passing it. Count these as four off-event alerts, not four confirmed crashes. These observations are manual timing judgments. The true physical impact times are unknown.

The separate motion pass took 40.049 s and produced one false candidate at 4.5 s in the Kranj control. A camera viewpoint change coincided with a drop in apparent motion and overlapping tracks. There were no motion candidates on either impact sequence or normal roundabout. The calibrated control uses cached track estimates, so its feature-loop speed is not vehicle detection throughput. Raw sample logs and the eight pending incident reports are in this directory. Candidate IDs are in real_summary.json. Controls and collision clips are labeled by purpose. None were automatically verified or dispatched.

## Footage provenance

- [EGM TEMMUZ 2022 Kaza 1](https://commons.wikimedia.org/wiki/File:EGM_TEMMUZ_2022_Kaza_1.webm), Emniyet Genel Müdürlüğü Trafik Başkanlığı. Wikimedia Commons lists a public-domain release. Original SHA-256 4309f49aaa6eab1fa5e04cd09824b5b8c9880a3c9d0114c2b112bd8e5d921760.
- [Multiple cars rear-end collision on highway](https://commons.wikimedia.org/wiki/File:Multiple_cars_rear-end_collision_on_highway.webm), Wikimedia Commons, marked public domain as automated footage. SHA-256 acc6d1af703f357968ed6947f5f9afdb4acb891266b8cffadef3192926f75122.
- [Car accident in Kranj (Slovenia) Rover 400 vs Renault Clio](https://commons.wikimedia.org/wiki/File:Car_accident_in_Kranj_(Slovenia)_Rover_400_vs_Renault_Clio.webm), DivjaSvinja, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Only the stopped opening segment was scored. SHA-256 f9a5b511952bda64ecbb4547a6e01441212111288a299ae75f1ba3bf323d84f4.
- RoundaboutHD camera 02, existing local project data, original 15 FPS. No independent redistribution permission is asserted. Keep footage and derived frames local.

WebM sources were transcoded to silent 10 FPS H.264, excerpted and annotated. Frames are resized for preview. Retain attribution with derivatives. See [model comparison](model_comparison.md) for model provenance and [application instructions](../../docs/ACCIDENT_DETECTION.md) for reproduction.

## Historical Batch 2 synthetic evaluation

No approved accident model was available. Zero real accident-model videos and zero real inference frames were evaluated. Candidate counts, false alarms, latency, throughput, hardware, threshold and accuracy metrics are unavailable for real inference. No independent ground truth was supplied.

The synthetic example used 86 scripted positive samples at score 0.90 with a 0.50 threshold. It produced one candidate at 5.0 s. The CSV contains only synthetic inputs. Evidence ID c720ad753e014d33a419e9d4613f30ee. This exercises application logic only.
