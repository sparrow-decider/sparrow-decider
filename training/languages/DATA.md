# Data used by sparrow-nano-languages

**Status: trained, not released.** None of this data is in this repository.

| Source | Used for | Licence | URL |
|---|---|---|---|
| Amazon MASSIVE 1.1, en-US, ta-IN, es-ES | train; dev for validation; test for T1-T6 | CC BY 4.0 | https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz (paper: arXiv 2204.08582; includes SLURP English) |
| CLINC150 (clinc_oos "plus", train) | train | CC BY 3.0 | https://huggingface.co/datasets/clinc/clinc_oos |
| BANKING77, train | train | CC BY 4.0 | https://huggingface.co/datasets/PolyAI/banking77 |
| Google SMOL (SmolDoc en-ta, SmolSent en-ta and en-es, GATITOS en-es) | train, sentence pairs and vocabulary | CC BY 4.0 | https://huggingface.co/datasets/google/smol |
| Tatoeba en-es pairs | train, sentence pairs and vocabulary | CC BY 2.0 France (tatoeba.org terms); the mirror's own card states no licence | https://huggingface.co/datasets/sentence-transformers/parallel-sentences-tatoeba |
| Aksharantar, Tamil. Only rows mined from IndicCorp/Samanantar (CC0) or typed for Aksharantar (AK-*, CC BY). Dakshina, Wikidata and "Existing" rows dropped | train, Latin-letter Tamil | CC0 / CC BY | https://huggingface.co/datasets/ai4bharat/Aksharantar |
| potion-multilingual-128M, revision 73908c34 | starting embedding and baseline | MIT | https://huggingface.co/minishlab/potion-multilingual-128M |
| MInDS-14 en-US, es-ES (transcripts only) | test only | CC BY 4.0 | https://huggingface.co/datasets/PolyAI/minds14 |
| SIB-200 test, en, ta, es | test only | CC BY-SA 4.0 | https://huggingface.co/datasets/Davlan/sib200 |
| IndicSentiment, Tamil and English originals | test only | CC0 per https://huggingface.co/datasets/mteb/IndicSentiment; the original card states none | https://huggingface.co/datasets/ai4bharat/IndicSentiment |

Option texts and questions in English, Tamil and Spanish (labels.py, label_text.psv) were written by a
language model for this project and have not been checked by a native speaker.

Rejected: Samanantar sentences (CC BY-NC on the Hugging Face card), Dakshina (share-alike), TamilMixSentiment (licence unknown),
and the general English corpora of the released models (licences not reviewed one by one for this use).
