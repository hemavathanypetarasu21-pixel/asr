# LingoSync: A Web-Based Automatic Speech Recognition Application for Malaysian Malay–English and Tamil–English Code-Switched Speech

**Hemavathany Petarasu**, **Prof. Madya Dr. Hishamudin Bin Isam**, **Dr. Derraz Radwhane**

School of Languages, Civilisation and Philosophy, Universiti Utara Malaysia

*Corresponding author: [insert student email address]*

## Abstract

Malaysian speakers may alternate between Malay and English or Tamil and English within a single conversation, creating challenges for automatic speech recognition (ASR) systems that are not designed for code-switched speech. This project developed LingoSync, a web-based application for recording or uploading Manglish (Malay–English) and Tanglish (Tamil–English) audio, generating a transcript, estimating the dialect, and producing an English translation. The application was implemented with a Next.js and React frontend and a Python FastAPI backend. Audio is converted to 16 kHz mono using FFmpeg; OpenAI Whisper is used for transcription and language-probability-based dialect estimation, while Google Gemini translates transcripts into English, with local Whisper translation as a fallback. Recordings and analysis results are stored in MongoDB, and Supabase provides authentication. A technical baseline evaluation compared Whisper tiny with automatic language detection and forced language selection on 300 held-out clips, equally divided between Malay–English and Tamil speech data. For the Tamil subset, forcing the known Tamil language token reduced word error rate (WER) from 110.23% to 97.56% and character error rate (CER) from 44.43% to 34.38%. However, the Tamil data consisted of read Tamil rather than naturally code-switched Tanglish, and error rates remained high. The results therefore support the usefulness of language-informed processing as a prototype strategy but do not establish production-level recognition accuracy or user satisfaction. LingoSync provides an integrated workflow for capturing, analysing, reviewing, and retaining multilingual speech recordings, while highlighting the need for a larger, human-verified Malaysian code-switched test corpus.

**Keywords:** code-switching, automatic speech recognition, Manglish, Tanglish, speech technology

## 1. Introduction

Multilingual communication is common in Malaysia, where speakers may combine Malay, English, and Tamil in everyday conversation. Such speech can change language within a sentence or utterance. This practice is often referred to as code-switching. A recogniser that expects one language at a time may misidentify the language or produce inaccurate transcripts when vocabulary, pronunciation, and grammar cross language boundaries. The broader lack of speech and language resources for many languages also limits the development and assessment of inclusive language technologies (Joshi et al., 2020).

General-purpose multilingual speech recognition has advanced substantially. Whisper, for example, was trained on large-scale multilingual audio and supports transcription and speech translation (Radford et al., 2023). Nevertheless, performance on a specific language pair or local speaking style cannot be assumed from broad multilingual coverage alone. Research on code-switched speech has shown that the availability of suitable training data is an important constraint, and that adaptation of multilingual speech representations can be useful when data are limited (Ogunremi et al., 2023).

LingoSync addresses this need through a single web application focused on Malaysian Malay–English and Tamil–English speech. Users can select a declared speech variety and speaker mode, record audio through a microphone or upload an audio file, and later request transcription, dialect estimation, and English translation. The application also stores the declared language and speaker mode alongside each recording. These details support review of individual recordings and provide structured metadata for potential future model development.

The objectives of the project are to: (1) develop a web application for capturing Manglish and Tanglish speech; (2) integrate speech transcription, dialect estimation, and English translation into a reviewable workflow; and (3) evaluate a Whisper tiny baseline on held-out Malay and Tamil speech clips using WER and CER. The intended users include people who need to inspect multilingual speech recordings and researchers or developers exploring Malaysian code-switched speech technology. The application is a prototype; the evaluation reported here concerns ASR output and does not constitute a formal user study.

## 2. Literature Review

### 2.1 Code-Switched Speech and Language Resources

Code-switching presents a recognition problem because an utterance may contain vocabulary from more than one language, while its pronunciation and grammatical structure reflect the speaker and context. A system can therefore produce errors even when each language is individually supported. Work on low-resource code-switched recognition has explored adapting multilingual speech representations rather than building a complete acoustic model from limited code-switched data (Ogunremi et al., 2023). This is relevant to LingoSync because openly usable, accurately transcribed Malaysian Tanglish data were not established as part of this project.

Language-resource gaps are not merely technical: languages and language varieties are unevenly represented in NLP and speech technologies (Joshi et al., 2020). For this reason, LingoSync records the user-declared language and speaker mode and retains audio for later review. The stored metadata are a foundation for future data collection, not evidence that the current application has already learned a dedicated Malaysian dialect model.

### 2.2 Multilingual Speech Recognition and Whisper

Whisper is a multilingual encoder–decoder speech model trained using large-scale weakly supervised audio and text. Its design supports speech recognition and speech translation, making it a practical baseline for a prototype that needs to combine these tasks (Radford et al., 2023). LingoSync uses Whisper for transcription and for estimating the language probabilities used in its dialect-classification step. The system maps Malay and Indonesian language codes to Manglish and the Tamil language code to Tanglish. When the Tamil recogniser output is in Tamil script, the application also provides a romanised form for display.

The availability of a multilingual pretrained model does not remove the need for local evaluation. In particular, automatic language identification can be uncertain when the speech contains multiple languages or differs from training data. LingoSync therefore compares an automatic-language baseline with an experiment in which the language token is forced using the known test-set language label. The latter is a diagnostic comparison: its language label is available from the dataset and must not be interpreted as a fully automatic result.

### 2.3 Existing Technologies and the Product Gap

Whisper provides transcription and local speech translation, while a separate language model can provide text translation. LingoSync combines these capabilities with recording storage, dialect estimation, model selection, playback, and a review interface. This integrated workflow is the product contribution; it is not a new speech-recognition architecture. The application uses Google Gemini for English translation when available and falls back to Whisper's local audio-translation function when the configured translation service cannot be used.

The data resources used for the baseline have important limits. The Malaysian Emilia podcast subset provides Malay–English conversational material, but the provenance of its transcripts is not confirmed by the project dataset record. The SLR65 corpus contains manually quality-checked Tamil read speech, not spontaneous Tamil–English code-switching (He et al., 2020; OpenSLR, n.d.). Consequently, the Tamil evaluation measures recognition of read Tamil represented in the project’s romanised target format; it does not directly measure real-world Tanglish recognition. This limitation motivates the collection of consented, human-transcribed code-switched speech.

## 3. Methodology and System Design

### 3.1 Development Approach

The project workflow is presented in practical development stages: requirements and workflow definition, interface and architecture design, implementation, functional verification, and ASR baseline evaluation. The available project documentation does not identify a formally conducted Design and Development Research (DDR) study or a controlled Agile process; this article therefore does not claim either methodology. The development objective was to produce a working prototype and assess a measurable speech-recognition baseline.

### 3.2 System Architecture

The frontend is implemented with Next.js, React, and Tailwind CSS. It provides the landing page, email/password authentication screens, a dashboard, recording workspace, insights view, and settings. The browser's MediaRecorder API is used for microphone capture. Axios communicates with the backend, and Supabase handles user authentication.

The backend uses Python and FastAPI to expose endpoints for recording, upload, model and language options, recording management, analysis, and settings. Supabase access tokens are verified by the backend. MongoDB stores recording metadata and analysis results, while GridFS stores audio files. FFmpeg decodes supported audio formats and converts audio to 16 kHz mono for Whisper.

The analysis sequence is as follows:

1. The user records audio or uploads an audio file and specifies a language and speaker mode.
2. The backend stores the audio and its metadata. Analysis is initiated separately by the user.
3. Whisper estimates language probabilities across audio windows. The system maps the relative Malay/Indonesian and Tamil probabilities to Manglish or Tanglish, subject to configured confidence and margin thresholds.
4. Whisper transcribes the audio using a code-switched prompt and a language token chosen from the detected dialect, or the user's declared language if no dialect is returned.
5. Gemini translates the transcript into English. If Gemini is unavailable, the backend uses Whisper's local speech-translation function and reports the fallback.
6. The transcript, detected dialect, confidence, translation, and model details are saved to the recording and shown in the insights interface.

**Figure 1.** LingoSync system architecture. *Insert an architecture diagram showing the browser frontend, FastAPI backend, Whisper/FFmpeg processing, Gemini translation, Supabase authentication, and MongoDB/GridFS storage.*

### 3.3 Product Design and Main Functions

The application's main interaction is divided between recording and review. The recording workspace allows users to choose Manglish or Tanglish, select a native or non-native speaker mode, choose available recognition and translation models, and either record or upload audio. The insights view lists saved recordings and provides playback, analysis, result review, model override, and deletion. The settings view supports profile and theme preferences, recording defaults, Gemini API-key management, and account security options.

The declared language and speaker mode are recorded with each item. They currently inform transcription or describe the recording; they are not themselves a trained speaker-adaptation model. The project also prepares a training-data workflow, including speaker-aware dataset splits and scripts for later model adaptation. Fine-tuning is not included in the baseline results reported below.

**Figure 2.** LingoSync recording workspace. *Insert a screenshot showing language, speaker-mode, model, and record/upload controls.*

**Figure 3.** LingoSync analysis results. *Insert a screenshot showing playback, transcript, dialect/confidence, and English translation.*

### 3.4 Data Preparation and Evaluation

The held-out evaluation set contained 300 clips: 150 from the Malaysian Emilia podcast subset and 150 from SLR65. Their total duration was approximately 0.74 hours. The project split datasets by speaker or available speaker-group key into training, validation, and test partitions, targeting a 70:15:15 duration ratio. The evaluation set was therefore separated from the corresponding training groups according to the project split procedure.

| Test source | Clips | Duration | Character of the data |
|---|---:|---:|---|
| Malaysian Emilia podcast subset | 150 | 0.47 hours | Malay–English Malaysian podcast speech; transcript provenance is not confirmed |
| SLR65 Tamil speech | 150 | 0.27 hours | Read Tamil speech with Tamil-script source transcripts; not naturally code-switched Tanglish |
| **Total** | **300** | **0.74 hours** | Two distinct speech conditions |

Two Whisper tiny conditions were evaluated on the same test clips: automatic language detection, and forced language selection based on the known language-pair label. The second condition is an oracle-style diagnostic, since the correct language label is supplied to the model. The evaluation script normalised text before scoring and romanised Tamil model output to compare it with romanised reference text. WER and CER were reported; WER can exceed 100% when insertions, deletions, and substitutions together exceed the number of reference words.

No participant usability study, questionnaire, or interview is documented in the project evidence reviewed for this article. User satisfaction, accessibility, and perceived translation quality are therefore outside the evaluation results presented here.

The repository also contains automated tests for translation-service network failure handling, fine-tuned Whisper inference on CPU, and safe handling of gated Tanglish data during review and packaging. These tests cover selected service and data safeguards; they do not represent end-to-end testing of every interface or a user evaluation.

## 4. Results and Discussion

### 4.1 Implemented Product

The developed prototype supports authenticated recording and upload, persistent recording storage, user-initiated analysis, transcript and dialect display, confidence reporting, English translation, and playback of saved audio. Its main contribution is an integrated interface and backend workflow for collecting and inspecting Malay–English and Tamil–English recordings. The recorded language and speaker-mode metadata also provide a basis for future dataset curation.

**Table 2. Whisper tiny baseline results on the 300-clip test set**

| Speech subset | Clips | Auto-detection WER | Auto-detection CER | Forced-language WER | Forced-language CER |
|---|---:|---:|---:|---:|---:|
| Malay–English subset | 150 | 75.68% | 45.40% | 75.31% | 45.85% |
| Tamil speech subset | 150 | 110.23% | 44.43% | 97.56% | 34.38% |
| **Overall** | **300** | **82.08%** | **45.13%** | **79.43%** | **42.70%** |

### 4.2 Baseline Evaluation

On the Tamil subset, automatic language detection selected an incorrect language for 54 of 150 clips (36%), according to the project's evaluation record. Forcing the known Tamil language token reduced WER by 12.67 percentage points and CER by 10.05 percentage points. This suggests that language selection affected recognition on this test subset. The forced condition, however, uses information that an automatic system would not necessarily know in advance. It should therefore be treated as a diagnostic upper-bound comparison rather than evidence that the application automatically achieves the forced-condition scores.

On the Malay–English subset, the forced-language condition changed WER only slightly, from 75.68% to 75.31%, while CER increased from 45.40% to 45.85%. This indicates that forcing a language token did not provide a uniform benefit across the two data subsets. Across all 300 clips, overall WER decreased from 82.08% to 79.43% and CER from 45.13% to 42.70%, with the improvement driven mainly by the Tamil read-speech subset.

These results show substantial remaining recognition error. They do not establish accurate performance on spontaneous Manglish or Tanglish because the test set is small and the Tamil subset is monolingual read speech. The Emilia transcript labels may also contain automatic transcription errors. In addition, the benchmark compares two language-selection conditions for the same pretrained Whisper tiny model; it is not a comparison against other ASR systems. Accordingly, the numerical results should be read as a preliminary technical baseline, not a comprehensive product-quality assessment.

### 4.3 Product Evaluation and Limitations

The software workflow can generate and store the intended outputs, but no structured study with target users is reported. The translation output was not assessed by bilingual human raters, and the application’s usability was not measured with a standard instrument. Future evaluation should separately assess functional correctness, transcript quality, dialect-classification reliability, translation adequacy, and ease of use.

The principal limitations are the absence of a sufficiently representative and human-verified Malaysian code-switched test corpus, the mismatch between read Tamil and spontaneous Tanglish, uncertainty about some source transcript provenance, high baseline WER/CER, and potentially slow inference with larger Whisper models on CPU. The forced-language test also assumes the correct language label, unlike fully automatic operation. These limitations restrict the conclusions that can be drawn from the reported metrics.

## 5. Conclusion, Implications, and Future Work

This project developed LingoSync, a web application that combines audio recording and upload with Whisper transcription, dialect estimation, English translation, and persistent review of results. Its architecture integrates a Next.js and React frontend, a FastAPI backend, FFmpeg audio preparation, Whisper, Google Gemini, MongoDB/GridFS, and Supabase authentication. The prototype fulfils its core integration objective by providing a complete workflow for submitting, analysing, and reviewing recordings.

The baseline evaluation indicates that supplying a known Tamil language token improved WER and CER on the Tamil read-speech subset, while changes on the Malay–English subset were small and mixed. The high error rates and test-data limitations show that the application should not yet be treated as a validated recogniser for everyday Malaysian code-switched speech. Its near-term value lies in providing a usable framework for collecting and inspecting recordings and in making performance gaps visible.

Future work should collect consented, naturally occurring Malay–English and Tamil–English speech with human-verified transcripts; include varied speakers and recording conditions; and evaluate on a speaker-independent test set that reflects real code-switching. Model adaptation, including the project's planned Whisper fine-tuning pathway, should be compared with the pretrained baseline under identical test conditions. Further work should also evaluate translation with bilingual reviewers and assess usability with representative users. These steps are needed before drawing conclusions about the system's effectiveness in real-world communication or learning contexts.

## References

He, F., Chu, S.-H. C., Kjartansson, O., Rivera, C., Katanova, A., Gutkin, A., Demirsahin, I., Johny, C., Jansche, M., Sarin, S., & Pipatsrisawat, K. (2020). Open-source multi-speaker speech corpora for building Gujarati, Kannada, Malayalam, Marathi, Tamil and Telugu speech synthesis systems. In *Proceedings of the 12th Language Resources and Evaluation Conference* (pp. 6494–6503). European Language Resources Association. https://aclanthology.org/2020.lrec-1.800/

Joshi, P., Santy, S., Budhiraja, A., Bali, K., & Choudhury, M. (2020). The state and fate of linguistic diversity and inclusion in the NLP world. In *Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics* (pp. 6282–6293). Association for Computational Linguistics. https://doi.org/10.18653/v1/2020.acl-main.560

mesolitica. (n.d.). *Malaysian-Emilia-v2* [Data set]. Hugging Face. https://huggingface.co/datasets/mesolitica/Malaysian-Emilia-v2

Ogunremi, T., Manning, C., & Jurafsky, D. (2023). Multilingual self-supervised speech representations improve the speech recognition of low-resource African languages with codeswitching. In *Proceedings of the 6th Workshop on Computational Approaches to Linguistic Code-Switching* (pp. 83–88). Association for Computational Linguistics. https://doi.org/10.18653/v1/2023.calcs-1.8

OpenSLR. (n.d.). *Crowdsourced high-quality Tamil multi-speaker speech data set (SLR65).* https://openslr.org/65/

Radford, A., Kim, J. W., Xu, T., Brockman, G., McLeavey, C., & Sutskever, I. (2023). Robust speech recognition via large-scale weak supervision. In *Proceedings of the 40th International Conference on Machine Learning* (Vol. 202, pp. 28492–28518). Proceedings of Machine Learning Research. https://proceedings.mlr.press/v202/radford23a.html
