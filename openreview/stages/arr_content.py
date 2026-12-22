from copy import deepcopy
from datetime import datetime

arr_metareview_recommendation_field = 'overall_assessment'

arr_tracks = [
    "Clinical and Biomedical Applications",
    "Computational Social Science and Cultural Analytics",
    "Dialogue and Interactive Systems",
    "Discourse and Pragmatics",
    "Efficient Methods for NLP",
    "Ethics, Bias, and Fairness",
    "Generation",
    "Human-Centered NLP and Human-AI Interaction",
    "Information Extraction",
    "Information Retrieval and Text Mining",
    "Interpretability and Analysis of Models for NLP",
    "Language Diversity and NLP for Low-resourced Languages",
    "Language Modeling",
    "Linguistic theories, Cognitive Modeling and Psycholinguistics",
    "Machine Learning for NLP",
    "Machine Translation",
    "Multilingualism and Cross-Lingual NLP",
    "Multimodality and Language Grounding to Vision, Robotics and Beyond",
    "NLP and Code Models",
    "NLP and Symbolic Reasoning",
    "NLP Applications",
    "Phonology, Morphology and Word Segmentation",
    "Question Answering",
    "Resources and Evaluation",
    "Semantics: Lexical and Sentence-Level",
    "Sentiment Analysis, Stylistic Analysis, and Argument Mining",
    "Summarization",
    "Speech Recognition, Text-to-Speech and Spoken Language Understanding",
    "Syntax: Tagging, Chunking and Parsing",
    "Special Theme (conference specific)"
]

contribution_types = [
                    "Approaches to low-resource settings",
                    "Approaches to low-compute settings (efficiency)",
                    "Data resources",
                    "Data analysis",
                    "Model analysis & interpretability",
                    "NLP engineering experiment",
                    "Position papers",
                    "Publicly available software and/or pre-trained models",
                    "Reproduction study",
                    "Surveys",
                    "Theory"
                ]

iso_639_1_languages = [
    "Abkhazian", "Afar", "Afrikaans", "Akan", "Albanian", "Amharic", "Arabic", "Aragonese",
    "Armenian", "Assamese", "Avaric", "Avestan", "Aymara", "Azerbaijani", "Bambara", "Bangla",
    "Bashkir", "Basque", "Belarusian", "Bihari languages", "Bislama", "Bosnian", "Breton", "Bulgarian",
    "Burmese", "Catalan", "Chamorro", "Chechen", "Chinese", "Church Slavic", "Chuvash", "Cornish",
    "Corsican", "Cree", "Croatian", "Czech", "Danish", "Divehi", "Dutch", "Dzongkha",
    "English", "Esperanto", "Estonian", "Ewe", "Faroese", "Fijian", "Finnish",
    "French", "Fula", "Galician", "Ganda", "Georgian", "German", "Greek", "Guarani",
    "Gujarati", "Haitian Creole", "Hausa", "Hebrew", "Herero", "Hindi", "Hiri Motu", "Hungarian",
    "Icelandic", "Ido", "Igbo", "Indonesian", "Interlingua", "Interlingue", "Inuktitut", "Inupiaq",
    "Irish", "Italian", "Japanese", "Javanese", "Kalaallisut", "Kannada", "Kanuri", "Kashmiri",
    "Kazakh", "Khmer", "Kikuyu", "Kinyarwanda", "Komi", "Kongo", "Korean", "Kuanyama",
    "Kurdish", "Kyrgyz", "Lao", "Latin", "Latvian", "Limburgish", "Lingala", "Lithuanian",
    "Luba-Katanga", "Luxembourgish", "Macedonian", "Malagasy", "Malay", "Malayalam", "Maltese", "Manx",
    "Marathi", "Marshallese", "Mongolian", "Māori", "Nauru", "Navajo", "Ndonga", "Nepali",
    "North Ndebele", "Northern Sami", "Norwegian", "Norwegian Bokmål", "Norwegian Nynorsk", "Nyanja", "Occitan", "Odia",
    "Ojibwa", "Oromo", "Ossetic", "Pali", "Pashto", "Persian", "Polish", "Portuguese",
    "Punjabi", "Quechua", "Romanian", "Romansh", "Rundi", "Russian", "Samoan", "Sango",
    "Sanskrit", "Sardinian", "Scottish Gaelic", "Serbian", "Shona", "Sichuan Yi", "Sindhi", "Sinhala",
    "Slovak", "Slovenian", "Somali", "South Ndebele", "Southern Sotho", "Spanish", "Sundanese", "Swahili",
    "Swati", "Swedish", "Tagalog", "Tahitian", "Tajik", "Tamil", "Tatar", "Telugu", "Thai",
    "Tibetan", "Tigrinya", "Tongan", "Tsonga", "Tswana", "Turkish", "Turkmen", "Twi",
    "Ukrainian", "Urdu", "Uyghur", "Uzbek", "Venda", "Vietnamese", "Volapük", "Walloon",
    "Welsh", "Western Frisian", "Wolof", "Xhosa", "Yiddish", "Yoruba", "Zhuang", "Zulu"
]


arr_submission_content = {
    "title": {
        "order": 1,
        "description": "Title of paper. Add TeX formulas using the following formats: $In-line Formula$ or $$Block Formula$$. \n\n Many authors in the past cycles had papers desk rejected because they did not acknowledge a resubmission, or filled the responsible NLP checklist incorrectly, or made some mistake with other metadata. Since July 2025 cycle we give the authors two extra days to edit the metadata after the submission deadline. This is in parallel with the deadline for filling the mandatory registration form for the designated service contributor (see below), which is also due at the same time. During this time some authors may receive warnings from us about potential problems in their submissions. All fields except the main paper pdf and the author list will remain editable. After that grace period the submission metadata is final.",
        "value": {
            "param": {
                "type": "string",
                "regex": "^.{1,250}$"
            }
        }
    },
    "authors": {
        "order": 2,
        "value": {
            "param": {
                "type": "string[]",
                "regex": "[^;,\\n]+(,[^,\\n]+)*",
                "hidden": True
            }
        }
    },
    "authorids": {
        "order": 3,
        "description": "Search for the author profile by first, middle and last name or email address. If the profile is not found, you can add the author by completing first, middle, and last names as well as author email address.\n\n NEW SINCE OCTOBER 2026: ACL has adopted [sustainable reviewer policy](https://aclrollingreview.org/sustainable-reviewing-2026), which caps individual author submissions to 20 in a single ARR cycle (and no more than 5 as a first or joint-first author). All authors are also required to have complete and accurate OpenReview profiles. While it is possible to initially register a submission with email only, **all authors must have a valid and complete OpenReview account within 48hours after submission deadline at the latest. The profiles must include ORCID and (for authors with prior publication history) DBLP / ACL Anthology links. Non-complying submissions will be desk rejected.** Malicious manipulation of account information is subject to publication ethics sanctions.",
        "value": {
            "param": {
                "type": "profile{}",
                "regex": "^~\\S+$|([a-z0-9_\\-\\.]{1,}@[a-z0-9_\\-\\.]{2,}\\.[a-z]{2,},){0,}([a-z0-9_\\-\\.]{1,}@[a-z0-9_\\-\\.]{2,}\\.[a-z]{2,})"
            }
        }
    },
    "service_contributor": {
        "order": 4,
        "description": "NEW SINCE OCTOBER 2026: ACL has adopted [sustainable reviewer policy](https://aclrollingreview.org/sustainable-reviewing-2026), which caps the submissions to the available reviewing capacity. Submissions without service capacity go into a lottery for whatever spare capacity remains. To be guaranteed reviewing, please provide the OpenReview ID of the designated service contributor, willing and qualified to review. Typically it is one of the authors, but other individuals can also be nominated, **as long as they are qualified for the track of the submission**. See [here](https://aclrollingreview.org/qualifications) for qualification requirements for various service roles, as well as instructions for automated qualification checks and applying for manual verification (by December 27 2026 at the latest for January 2027 review cycle). \n\n A single contributor can be nominated for at most 2 submissions. Within 48h after submission deadline at the latest, the contributors must (a) file a **registration form** at the latest, confirming the submissions for which they will serve, and that they vouch for the quality of submission, (b) have **complete and accurate OpenReview profiles**. This includes ORCID, DBLP, Anthology links. In case of any emergencies during review process, the designated service contributors must file an emergency declaration, providing a qualified and willing replacement (otherwise any submissions they serve as contributors for, or are authors of, will be **desk-rejected**).\n\n Search for the contributor profile by first, middle and last name or email address.",
        "value": {
            "param": { 
                "type": "profile{}",
                "optional": True,
                "regex": "^~\\S+$|([a-z0-9_\\-\\.]{1,}@[a-z0-9_\\-\\.]{2,}\\.[a-z]{2,},){0,}([a-z0-9_\\-\\.]{1,}@[a-z0-9_\\-\\.]{2,}\\.[a-z]{2,})"
            }
        }
    },
    "Scope": {
        "order": 5,
        "description": "Briefly summarize the **main** contribution of your paper, and how it advances NLP/CL (1-2 sentences). E.g.: new evidence for a theoretical problem X, new resource for a previously uncovered linguistic niche Y, advancing a NLP application such as QA/summarization. \n\n Out-of-scope submissions will be **desk rejected**, and this process wastes the time of both the authors and the service contributors. Please note that ACL is not a generic machine learning venue. Simply using LLMs for solving a non-NLP problem is not enough. Neither is proposing a method for computational methods, optimizations, security, etc., unless it is specifically shown to advance **computational processing of natural language**.",
        "value": {
            "param": {
                "fieldName": "Scope",
                "type": "string",
                "minLength": 1,
                "maxLength": 280,                
                "optional": False
            }
        }
    },
    "abstract": {
        "order": 6,
        "description": "Abstract of paper. Add TeX formulas using the following formats: $In-line Formula$ or $$Block Formula$$.",
        "value": {
            "param": {
                "type": "string",
                "maxLength": 5000,
                "markdown": True,
                "input": "textarea"
            }
        }
    },
    "pdf": {
        "order": 7,
        "description": "Upload a PDF file that ends with .pdf. To avoid desk rejection, please consult the ARR [list of common submission issues](https://aclrollingreview.org/authorchecklist).",
        "value": {
            "param": {
                "type": "file",
                "maxSize": 50,
                "extensions": [
                    "pdf"
                ]
            }
        }
    },
    "source_files": {
        "order": 8,
        "description": "NEW: Please upload the source files for your submission as an archive file (including the main .tex, .sty, bibliography, and any media). These files will NOT be made visible to reviewers, but the chairs may use them for reference when they resolve cases flagged for desk rejection. The provided source files do *not* have to compile the way arxiv submissions do, but we will desk reject submissions where we find that the source files to not match the submissions in content. This field counts as part of metadata, and can be edited in the grace period of 48 hours after submission. The source files do not have to be anonymized (they will only be accessible to program chairs and editors). \\ We are aware that some community members prefer alternative markup systems such as typst. Unfortunately, we cannot officially support them, and in the future we will expect latex source submissions to support the automated checking pipeline. If you used an unofficial template in an alternative markup language, for January 2027 submissions please upload the source file in the markup language you used to prepare your submission, including bibliography. Note: the Word template has been officially discontinued in 2025.",
        "value": {
            "param": {
                "type": "file",
                "maxSize": 200,
                "extensions": [
                    "tgz",
                    "zip"
                ]               
            }
        }
    },
    "paper_type": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Long",
                    "Short"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Long or short. See the CFP for the requirements for long and short papers.",
        "order": 9
    },
    "research_area": {
        "value": {
            "param": {
                "input": "radio",
                "enum": arr_tracks,
                "optional": False,
                "type": "string"
            }
        },
        "description": "Research Areas / Tracks. Select the most relevant research area / track for your paper. This will be used to inform the reviewer and area chair assignment.",
        "order": 10
    },
    "research_area_keywords": {
        "order": 11,
        "description": "Area-specific keywords. Please provide a comma-separated list of keywords from this page: https://aclrollingreview.org/areas",
        "value": {
            "param": {
                "type": "string",
                "regex": "^.{1,250}$"
            }
        }
    },
    "contribution_types": {
        "value": {
            "param": {
                "input": "radio",
                "enum": contribution_types,
                "optional": False,
                "type": "string[]"
            }
        },
        "description": "Which of the following types of contributions does your paper make? This will inform the reviewers and meta-reviewer about what to look for in your work. If there are several, select the type of the primary contribution.",
        "order": 12
    },
    "languages_studied": {
        "value": {
            "param": {
                "optional": True,
                "type": "string[]",
                "input": "select",
                "enum": iso_639_1_languages
            }
        },
        "description": "Please select the **human languages** (not formal/programming languages!) studied in your submission. This form supports languages in the ISO 639-3 standard.",
        "order": 13
    },
    "other_languages": {
        "value": {
            "param": {
                "optional": True,
                "type": "string"
            }
        },
        "description": "If a **human** language studied in your submission is not listed above, list it here. This field does NOT refer to formal languages.",
        "order": 14
    },
    "previous_URL": {
        "value": {
            "param": {
                "regex": r'^https:\/\/openreview\.net\/forum\?id=[A-Za-z0-9_-]+$',
                "optional": True,
                "type": "string",
                "mismatchError": "must be a valid link to an OpenReview submission with the exact format: https://openreview.net/forum?id=<paper_id> (without any additional parameters, no commas, and no multiple URLs)"
            }
        },
        "description": "[COMPULSORY IF THIS IS A RESUBMISSION]: Provide the URL of your previous submission to ACL Rolling Review (this URL will look like https://openreview.net/forum?id=<some string>). Make sure to only add the paper id and not other parameters after &. Submissions that do not acknowledge prior versions reviewed at ARR can be desk rejected (see ARR CFP: https://aclrollingreview.org/cfp#resubmission-policy).",
        "order": 15
    },
    "explanation_of_revisions_PDF": {
        "value": {
            "param": {
                "type": "file",
                "maxSize": 80,
                "extensions": [
                    "pdf"
                ],
                "optional": True
            }
        },
        "description": "[COMPULSORY IF THIS IS A RESUBMISSION]: Upload a single PDF describing how you have changed your paper in response to your previous round of reviews. Note: this should NOT be a printout of your comments from the in-cycle author response period. This should be a new document that maintains anonymity and describes changes since your last submission. If any changes to the author list were made in the resubmission, do NOT include this information here. To facilitate the new automated format checking, it must only be submitted as a separate file (**not prepended to the main document**). See more details in the ARR CFP: https://aclrollingreview.org/cfp#resubmission-policy",
        "order": 16
    },
    "justification_for_author_changes": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "description": "If there were any changes to the author list since the original submission, please justify it here. Do NOT include this information in the above explanation of revisions PDF, as this will be a breach of anonymity.",
        "order": 17
    },
    "reassignment_request_area_chair": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I want a different area chair for our submission",
                    "No, I want the same area chair from our previous submission (subject to their availability).",
                    "This is not a resubmission"
                ],
                "type": "string"
            }
        },
        "description": "Do you want your submission to go to a different area chair? If you want your submission to go to the same area chair and they are unavailable this cycle, you will be assigned a new area chair.",
        "order": 18
    },
    "reassignment_request_reviewers": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I want a different set of reviewers",
                    "No, I want the same set of reviewers from our previous submission (subject to their availability)",
                    "This is not a resubmission"
                ],
                "type": "string"
            }
        },
        "description": "Do you want your submission to go to a different set of reviewers? If you want your submission to go to the same set of reviewers and at least one are unavailable this cycle, you will be assigned new reviewers in their place.",
        "order": 19
    },
    "justification_for_not_keeping_action_editor_or_reviewers": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "description": "Please specify reason for any reassignment request. Reasons may include clear lack of expertise in the area or dismissing the work without any concrete comments regarding correctness of the results or argumentation, limited perceived impact of the methods or findings, lack of clarity in exposition, or other valid criticisms. It is up to the discretion of the area chairs or editors in chief regarding whether to heed these requests.",
        "order": 20
    },
    "concurrent_submissions": {
        "order": 21,
        "description": "If there are any related concurrent submissions from the same author(s) to the same ARR cycle or any other venue, you must disclose them. For each related submission, list its title, venue, and a brief description of how it is different from this submission. If the concurrent submission is to this ARR cycle, please also include its submission ID. Any concurrent submissions must also be discussed in the related work in the submission (see ARR cfp).",
        "value": {
            "param": {
                "type": "string",
                "maxLength": 5000,
                "markdown": True,
                "optional": True,
                "input": "textarea"
            }
        }
    },
    "concurrent_submissions_files": {
        "value": {
            "param": {
                "type": "file",
                "maxSize": 50,
                "optional": True,
                "extensions": [
                    "tgz",
                    "zip"
                ],
                "optional": True
            }
        },
        "description": "If you have any related concurrent submissions from the same author(s), please enclose **anonymized** pdf files here (as a.tgz or .zip archive).",
        "order": 22
    },
    "software": {
        "value": {
            "param": {
                "type": "file",
                "maxSize": 200,
                "extensions": [
                    "tgz",
                    "zip"
                ],
                "optional": True
            }
        },
        "description": "Each ARR submission can be accompanied by one .tgz or .zip archive containing software (max. 200MB).",
        "order": 23
    },
    "data": {
        "value": {
            "param": {
                "type": "file",
                "maxSize": 200,
                "extensions": [
                    "tgz",
                    "zip"
                ],
                "optional": True
            }
        },
        "description": "Each ARR submission can be accompanied by one .tgz or .zip archive containing data (max. 200MB).",
        "order": 24
    },
    "preprint": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "yes",
                    "no"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Would the authors like ARR to release a public anonymous pre-print of the submission?",
        "order": 25
    },
    "preprint_status": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "There is a non-anonymous preprint (URL specified in the next question).",
                    "We plan to release a non-anonymous preprint in the next two months (i.e., during the reviewing process).",
                    "We are considering releasing a non-anonymous preprint in the next two months (i.e., during the reviewing process).",
                    "There is no non-anonymous preprint and we do not intend to release one. (this option is binding)"
                ],
                "type": "string"
            }
        },
        "description": "Is there are a publicly available non-anonymous preprints of this paper, or do you plan to release one? Note, all options for this question are permitted under the updated ACL preprint policy. We are collecting this information to help inform the review process. The last option is binding, i.e. you cannot change your mind later in the cycle. \n\n NB: this category is about the possibility of deanonymization, rather than any specific publication channel such as arXiv. So e.g. withdrawn publications from other conferences also count as preprints, as long as they reveal the authors' names.",
        "order": 26
    },
    "existing_preprints": {
        "value": {
            "param": {
                "regex": ".{1,1000}",
                "optional": True,
                "type": "string"
            }
        },
        "description": "If there are any publicly available non-anonymous preprints of this paper, please list them here (provide the URLs please).",
        "order": 27
    },
    "preferred_venue": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "AACL",
                    "ACL",
                    "COLING",
                    "EACL",
                    "EMNLP",
                    "NAACL",
                    "Another venue that accepts ARR reviews"
                ],
                "type": "string"
            }
        },
        "description": "If you have a venue that you are hoping to submit this paper to, please enter it here. You must enter the designated acronym from this list: https://aclrollingreview.org/dates. Note that entering a preferred venue is not a firm commitment to submit your paper to this venue, but it will help ARR and the venue chairs in planning, so we highly recommend filling in your current intentions. Please enter only your first choice.",
        "order": 28
    },
    "visa_needs": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "yes",
                    "no"
                ],
                "type": "string",
                "optional": False
            }
        },
        "description": "If this submission is successfully reviewed, committed and accepted to your target venue specified above, will the presenting author need a visa to attend the conference? This question is only to assist the program chairs with estimating the visa needs of the prospective participants.",
        "order": 29
    },
    "country_of_origin": {
        "value": {
            "param": {
                "type": "string",
                "minLength": 1,
                "markdown": False,
                "optional": False
            }
        },
        "description": "If this submission is successfully reviewed, committed and accepted to your target venue specified above, and the presenting author would need a visa to attend, what is the country of their origin? This question is only to assist the program chairs with estimating the visa needs of the prospective participants. Please specify the country with the two-letter country code, e.g. 'CN' for China (https://en.wikipedia.org/wiki/List_of_ISO_3166_country_codes)",
        "order": 30
    },
    "REVAS_consent": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                    ],
                    "optional": False,
                    "type": "string"
            }
        },
        "description": "Do you allow reviewers to upload your submission to REVAS tool, for the purpose of verifying the correctness of their review? This is experimental new functionality that supports checking that the criticisms are not addressed somewhere in the paper. No submission content will be stored by REVAS or any third parties after the end of review assistance session.",
        "order": 31
  },
    "consent_to_share_data": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "yes",
                    "no"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "I agree for the anonymized metadata associated with my submission to be included in a publicly available dataset. This dataset WILL include scores, anonymized paper and reviewer IDs that allow grouping the reviews by paper and by reviewer, as well as acceptance decisions and other numerical and categorical metadata. This dataset WILL NOT include any textual or uniquely attributable data like names, submission titles and texts, review texts, author responses, etc. Your decision to opt-in the data does not affect the reviewing of your submission in any way.",
        "order": 32
    },
    "consent_to_share_submission_details": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "On behalf of all authors, we agree to the terms above to share our submission details."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Upon submitting this paper, authors agree to allow us to share their submission details (such as title, author names, and potentially abstract) with program committees from other conference venues for the purpose of verifying compliance with submission requirements.",
        "order": 33
    },
    "author_submission_checklist": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "yes",
                    "no"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "On behalf of all authors, I confirm that this submission adheres to ARR requirements, and that **the responsible NLP checklist accompanying this submission will be completed 48h after submission deadline at the latest** (the checklist task is now separate, and it will appear in the author console after making a submission). I further confirm that **all authors are aware of the duty to have complete and accurate OpenReview profiles**, under penalty of desk rejection. The named **service contributor, if any, is aware of their duties and will complete the registration form 48h after submission deadline at the latest**. The form becomes available after a submission, so it is possible to fill it as soon as a submission is made, even if the submission file is not yet final.\n\n Note: to help the authors avoid desk rejections, we prepared a list of common submission problems to check for: https://aclrollingreview.org/authorchecklist",
        "order": 34
    },
    "Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement": {
        "order": 35,
        "description": "Please read and decide whether to transfer the license to your blind submission draft and its associated peer reviewing data in the current and/or previous iterations of ARR.\n*** DISCLAIMER ***\nYour participation is strictly voluntary. By transferring this license you grant ACL the right to distribute your draft and associated peer reviews. In particular, we may include your draft with donated review texts and scores in research datasets. Please note, to attribute authors for their draft, the author names are explicitly listed along with the draft and its associated peer reviews. Only reviews for accepted papers will be eventually made publicly available. The reviewers have to agree to the release of the textual review data associated with your submission.\n\nThis Blind Submission License Agreement (\"Agreement\") is entered into between the Association for Computational Linguistics (\"ACL\") and the Authors listed in connection with Authors’ blind submission paper listed above (referred as \"Blind Submission Content\").\nIn exchange of adequate consideration, ACL and the Authors agree as follows:\n\nSection 1: Grant of License\nAfter the peer review process is concluded and upon acceptance of the paper, Authors grant ACL a worldwide, irrevocable, and royalty-free license to use the blind submission paper version and, if applicable, the associated amendment notes and author responses to reviewers’ inquiries  (referred as \"Content\"). The foregoing license grants ACL the right to reproduce, publish, distribute, prepare derivative work, and otherwise make use of the Content, and to sub-license the Content to the public according to terms of the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.\nNotwithstanding the foregoing, the Parties acknowledge and agree that this Agreement does not transfer to ACL the ownership of any proprietary rights pertaining to the Content, and that the Authors retain their respective ownership in and to the Content.\n\nSection 2: Permission to Publish Peer Reviewers Content\nAfter the peer review process is concluded and upon acceptance of the paper, Authors have the option to grant ACL permission to publish peer reviewers content associated with the Content, which may include text, review form\nscores and metadata, charts, graphics, spreadsheets, and any other materials developed by peer reviewers in connection with the peer review process.\n\nSection 3: Attribution and Public Access License\nA. The Parties agree that for purpose of administering the public access license, ACL will be\nidentified as the licensor of the Content with the following copyright notice:\n\nCopyright © 2023 administered by the Association for Computational Linguistics (ACL) on behalf of the authors and content contributors. Content displayed on this webpage is made available under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.\n\nB. The Parties understand and acknowledge that the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License is irrevocable once granted unless the licensee breaches the public access license terms.\n\nSection 4: Effective Date\nThe grant of license pursuant to Section 1 and permission to publish peer reviewers content pursuant to Section 2 becomes effective in the event Authors’ blind submission paper has passed through this ACL Rolling Review cycle's peer review process and the cycle has ended; the end of a cycle is marked by the fact that authors received both the assigned peer review reports and the final meta-review report for this submission.\n\nSection 5: Warranty\nAuthors represent and warrant that the Content is Authors’ original work and does not infringe on the proprietary rights of others. Authors further warrant that they have\nobtained all necessary permissions from any persons or organizations whose materials are included in the Content, and that the Content includes appropriate citations that give credit to the original sources.\n\nSection 6: Legal Relationship\nThe Parties agree that this Agreement is not intended to create any joint venture, partnership, or agency relationship of any kind; and both agree not to contract any obligations in the name of the other.\n\nBy selecting 'On behalf of all authors, I agree' below, I confirm that all Authors have agreed to the above terms and that I am authorized to execute this Agreement on their behalf. Optionally, if you wish to transfer the license to the peer reviewing and blind submission data of all previous versions of this paper submitted to ARR, please select 'On behalf of all authors, I agree for all previous versions of this submission'.",
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "On behalf of all authors, I agree",
                    "On behalf of all authors, I do not agree",
                    "On behalf of all authors, I agree for this and all previous versions of this submission"
                ],
                "input": "radio",
                "scroll": True,
                "optional": False
            }
        }
    }
}


responsible_nlp_checklist = {
   "A1_potential_risks": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you discuss any potential ethical, societal or environmental risks of your work? \n\nThis question and those that follow are from the Responsible Research Checklist, please see this page for advice on filling it in: https://aclrollingreview.org/responsibleNLPresearch/. Please note that inappropriate or missing answers to checklist questions can be grounds for DESK REJECTION. If your answer to a given question is 'yes' or 'no', rather than 'n/a', the 'elaboration' fields MUST be filled in.\n\n Responsible NLP checklist is part of the reviewing process, and it also becomes part of the submission's record for the broader audience. It will be part of submission page if you chose to make it public as an anonymous preprint, and it be included with final publication on ACL Anthology (you will be able to provide a camera-ready version).",
        "order": 35
    },
    "A1_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number (we recommend placing such material in the 'Ethical Considerations' section that does not count towards page limit). For no, justify why not.",
        "order": 36
    },
    "B_use_or_create_scientific_artifacts": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "type": "string"
            }
        },
        "description": "Did you use or create scientific artifacts? (e.g. code, datasets, models)",
        "order": 37
    },

    "B1_cite_creators_of_artifacts": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "If you used existing scientific artifacts (code, data, models), did you cite the original creators?",
        "order": 38
    },
    "B1_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 39
    },
    "B2_discuss_the_license_for_artifacts": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "If you are releasing any artifacts building on prior artifacts or data, did you ensure that the original license and/or the rights of the original creators allow you to do so?",
        "order": 40
    },
    "B2_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 41
    },
    "B3_data_contains_personally_identifying_info": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "If you are releasing any artifacts that could contain personally identifiable information (unless it is necessary for the research goals), did you discuss what steps were taken to mitigate this?",
        "order": 42
    },
    "B3_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 43
    },
    "B4_data_contains_offensive_content": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "If you are releasing any artifacts that could contain objectionable content (e.g. offensive text, deepfakes, propaganda, unless it is necessary for the research goals), did you discuss what steps were taken to mitigate this?",
        "order": 44
    },
    "B4_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 45
    },
    "B5_documentation_of_artifacts": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you provide documentation of the artifacts, e.g., coverage of domains, languages, and linguistic phenomena, demographic groups represented, etc.?",
        "order": 46
    },
    "B5_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 47
    },
    "B6_statistics_for_data": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you report relevant statistics like the number of examples, details of train/test/dev splits, etc. for the data that you used/created?",
        "order": 48
    },
    "B6_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 49
    },
    "B7_synthetic_data": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "If you created any synthetic data, or relied on LLM annotation, did you provide meaningful human validation, or a justification for why it is not needed? Overall, synthetic data is expected to be validated as correctly representing the target phenomenon, beyond a cursory check by the authors (unless there is a good reason why this is not possible or not needed in this specific case). Likewise, automated annotations should come with meaningful quality assessments, unless the same judge model was already validated in the same context.",
        "order": 50
    },
    "B7_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 51
    },

    "C_computational_experiments": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "type": "string"
            }
        },
        "description": "Is the main goal of this work to present results of computational experiments?",
        "order": 52
    },
    "C1_model_size_and_budget": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you report the number of parameters in the models used, the total computational budget (e.g., GPU hours), and computing infrastructure used?",
        "order": 53
    },
    "C1_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 54
    },
    "C2_experimental_setup_and_hyperparameters": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you discuss the experimental setup, e.g. hyperparameter search, best-found hyperparameter values, number and selection of in-context examples?",
        "order": 55
    },
    "C2_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 56
    },
    "C3_descriptive_statistics": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you report descriptive statistics about your results (e.g., error bars around results, summary statistics from sets of experiments), and is it transparent whether you are reporting the max, mean, etc. or just a single run?",
        "order": 57
    },
    "C3_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 58
    },
    "C4_parameters_for_packages": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "If you used existing packages (e.g., for preprocessing, for normalization, or for evaluation, such as NLTK, ROUGE, LM Evaluation Harness etc.), did you report the implementation, model, and parameter settings used?",
        "order": 59
    },
    "C4_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 60
    },
    "D_human_subjects_including_annotators": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "type": "string"
            }
        },
        "description": "Did you use human annotators (e.g., crowdworkers) or research with human participants?",
        "order": 61
    },
    "D1_instructions_given_to_participants": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you report the full text of instructions given to participants, including e.g., screenshots, disclaimers of any risks to participants or annotators, etc.?",
        "order": 62
    },
    "D1_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 63
    },
    "D2_recruitment_and_payment": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you report information about how you recruited (e.g., crowdsourcing platform, students), collected consent from, and paid the participants? If applicable, did you discuss if the payment was adequate and participation free of coercion? (except the case where all annotations were provided by the authors of the submission)",
        "order": 64
    },
    "D2_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 65
    },
    "D3_data_consent": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you discuss whether and how consent was obtained from people whose data you're using/curating? (except the case where all annotations were provided by the authors of the submission)",
        "order": 66
    },
    "D3_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 67
    },
    "D4_ethics_review_board_approval": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Was the data collection protocol approved (or determined exempt) by an ethics review board in the relevant institutional framework?",
        "order": 68
    },
    "D4_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 69
    },
    "D5_annotator_population": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "Did you report the relevant demographic and geographic characteristics of the annotator population that is the source of the data? (except the case where all annotations were provided by the authors of the submission)",
        "order": 70
    },
    "D5_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number. For no, justify why not.",
        "order": 71
    },    
    "E_substantive_ai_assistance_in_research_or_writing": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "type": "string"
            }
        },
        "description": "Did you use AI assistants (e.g., ChatGPT, Copilot) in your research (except as a research object), coding (beyond IDE autocomplete), or writing (beyond grammar or spell-checking)?",
        "order": 72
    },
    "E1_information_about_substantive_ai_assistance": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "N/A"
                ],
                "type": "string"
            }
        },
        "description": "If you used any AI assistants for any substantive assistance in writing (beyond grammar or spell-checking), coding (beyond IDE autocomplete), or literature search, did you include information about your use? This question does NOT apply to LLMs used as research objects.",
        "order": 73
    },
    "E1_elaboration": {
        "value": {
            "param": {
                "minLength": 1,
                "type": "string",
                "optional": True
            }
        },
        "description": "[COMPULSORY IF YES/NO] For yes, provide a section number, or include your elaboration directly in the checklist response. For no, justify why not.",
        "order": 74
    }    
}
 

arr_author_consent_content = {
    "Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement": {
        "order": 1,
        "description": (
            "Association for Computational Linguistics - Blind Submission License Agreement\n\n"
            "Please read and decide whether to transfer the license to your blind submission draft and its associated peer reviewing data in the current and/or previous iterations of ARR.\n"
            "*** DISCLAIMER ***\n"
            "Your participation is strictly voluntary. By transferring this license you grant ACL the right to distribute your draft and associated peer reviews. In particular, we may include your draft with donated review and meta-review texts, and scores, their revision history, and author-flagged review issues in research datasets. Please note, to attribute authors for their draft, the author names are explicitly listed along with the draft and its associated peer reviews and meta-review. Only reviews for accepted papers will be made publicly available directly after acceptance. For papers that are not accepted, the donated data will be kept confidential for the two years following the submission date and then released to the public. The reviewers have to agree to the release of the textual review data associated with your submission. There exists a risk of re-identifying reviewers through authorship profiling which indirectly affects the status of the author-flagged review issues. Only the reviews and meta-reviews that were explicitly donated are included in the dataset, all others are discarded. The corresponding author needs to agree on behalf of all authors.\n\n"
            "Name of the ACL Conference: ACL Rolling Review\n\n"
            "Blind Submission Title: as stated above\n\n"
            "Authors' names: as stated above\n\n"
            "This Blind Submission License Agreement (“Agreement”) is entered into between the Association for Computational Linguistics (“ACL”) and the Authors listed in connection with Authors’ blind submission paper listed above (referred as “Blind Submission Content”).\n\n"
            "In exchange of adequate consideration, ACL and the Authors agree as follows:\n\n"
            "Section 1: Grant of License\n"
            "After the peer review process is concluded, Authors grant ACL a worldwide, irrevocable, and royalty-free license to use the blind submission paper version and, if applicable, the associated amendment notes and author responses to reviewers’ inquiries, and author-flagged review issues (referred as “Content”). The foregoing license grants ACL the right to reproduce, publish, distribute, prepare derivative work, and otherwise make use of the Content, and to sub-license the Content to the public according to terms of the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.\n"
            "Notwithstanding the foregoing, the Parties acknowledge and agree that this Agreement does not transfer to ACL the ownership of any proprietary rights pertaining to the Content, and that the Authors retain their respective ownership in and to the Content.\n\n"
            "Section 2: Permission to Publish Peer Reviewers' Content\n"
            "After the peer review process is concluded, Authors have the option to grant ACL permission to publish peer reviewers content associated with the Content, which may include text, review form scores and metadata, charts, graphics, spreadsheets, author-flagged review issues, the before- and after-rebuttal versions of the review text and scores, the meta-review and any other materials developed by peer reviewers in connection with the peer review process.\n\n"
            "Section 3: Attribution and Public Access License\n"
            "A. The Parties agree that for purpose of administering the public access license, ACL will be identified as the licensor of the Content with the following copyright notice:\n\n"
            "Copyright © 2026 administered by the Association for Computational Linguistics (ACL) on behalf of the authors and content contributors. Content displayed on this webpage is made available under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.\n\n"
            "B. The Parties understand and acknowledge that the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License is irrevocable once granted unless the licensee breaches the public access license terms.\n\n"
            "Section 4: Effective Date\n"
            "The grant of license pursuant to Section 1 and permission to publish peer reviewers content pursuant to Section 2 becomes effective in the event Authors' blind submission paper is accepted for publication by ACL, or upon the passing of two years from the date of submission, whichever event occurs first. If the blind submission paper is not accepted, the Content and associated peer reviewers content will remain confidential until the two years from the date of submission have passed.\n\n"
            "Section 5: Warranty\n"
            "Authors represent and warrant that the Content is Authors’ original work and does not infringe on the proprietary rights of others. Authors further warrant that they have obtained all necessary permissions from any persons or organizations whose materials are included in the Content, and that the Content includes appropriate citations that give credit to the original sources.\n\n"
            "Section 6: Legal Relationship\n"
            "The Parties agree that this Agreement is not intended to create any joint venture, partnership, or agency relationship of any kind; and both agree not to contract any obligations in the name of the other.\n\n"
            "Agreement\n\n"
            "By selecting 'On behalf of all authors, I agree' below, I confirm that all Authors have agreed to the above terms and that I am authorized to execute this Agreement on their behalf. Optionally, if you wish to transfer the license to the peer reviewing and blind submission data of all previous versions of this paper submitted to ARR, please select 'On behalf of all authors, I agree for all previous versions of this submission'."
        ),
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "On behalf of all authors, I agree",
                    "On behalf of all authors, I do not agree",
                    "On behalf of all authors, I agree for this and all previous versions of this submission"
                ],
                "input": "radio",
                "scroll": True,
                "optional": False
            }
        }
    }
}

hide_fields = [
    "TLDR",
    "justification_for_author_changes",
    "preferred_venue",
    "visa_needs",
    "country_of_origin",
    "consent_to_share_data",
    "consent_to_share_submission_details",
    "existing_preprints",
    "preprint",
    "existing_preprints",
    "preprint_status",
    "service_contributor"
    "Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement",
    "concurrent_submissions",
    "concurrent_submissions_files",
    "REVAS_consent",
    "source_files"
]

hide_fields_from_public = [
    "software",
    "data",
    "previous_URL",
    "explanation_of_revisions_PDF",
    "reassignment_request_area_chair",
    "reassignment_request_reviewers",
    "justification_for_not_keeping_action_editor_or_reviewers",
    "author_submission_checklist",
    "service_contributor",
    "justification_for_author_changes",
    "preferred_venue",
    "visa_needs",
    "country_of_origin",
    "consent_to_share_data",
    "consent_to_share_submission_details",
    "existing_preprints",
    "preprint",
    "existing_preprints",
    "preprint_status",
    "service_contributor",
    "concurrent_submissions",
    "concurrent_submissions_files",
    "REVAS_consent"    
    "source_files"
    # "A1_potential_risks",
    # "A1_elaboration",
    # "B_use_or_create_scientific_artifacts",
    # "B1_cite_creators_of_artifacts",
    # "B1_elaboration",
    # "B2_discuss_the_license_for_artifacts",
    # "B2_elaboration",
    # "B3_data_contains_personally_identifying_info",
    # "B3_elaboration",
    # "B4_data_contains_offensive_content",
    # "B4_elaboration",
    # "B5_documentation_of_artifacts",
    # "B5_elaboration",
    # "B6_statistics_for_data",
    # "B6_elaboration",
    # "C_computational_experiments",
    # "C1_model_size_and_budget",
    # "C1_elaboration",
    # "C2_experimental_setup_and_hyperparameters",
    # "C2_elaboration",
    # "C3_descriptive_statistics",
    # "C3_elaboration",
    # "C4_parameters_for_packages",
    # "C4_elaboration",
    # "D_human_subjects_including_annotators",
    # "D1_instructions_given_to_participants",
    # "D1_elaboration",
    # "D2_recruitment_and_payment",
    # "D2_elaboration",
    # "D3_data_consent",
    # "D3_elaboration",
    # "D4_ethics_review_board_approval",
    # "D4_elaboration",
    # "D5_annotator_population",
    # "D5_elaboration",
    # "E_substantive_ai_assistance_in_research_or_writing",
    # "E1_information_about_substantive_ai_assistance",
    # "E1_elaboration",
]

arr_official_review_content = {
    "paper_summary": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 1,
        "description": " Please make sure that you are familiar with the latest version of ARR reviewer guidelines, especially with respect to AI assistance: https://aclrollingreview.org/reviewerguidelines#-task-3-write-a-strong-review \n\n Note that the reviewer names are anonymous to the authors, but are VISIBLE to the senior researchers serving as area chairs, senior chairs and program chairs. Authors will have an opportunity to submit issue reports for problematic reviews, to be considered by area chairs (https://aclrollingreview.org/authors#step2.2). Highly problematic reviews may result in penalties, and great reviews may result in awards (https://aclrollingreview.org/incentives2025). ARR is currently experimenting with a review assistant tool, which you may optionally use to check for some common review issues (https://revas.mbzuai.ac.ae/). \n\n\n\n Describe what this paper is about. This should help the program and area chairs to understand the topic of the work and highlight any possible misunderstandings. Maximum length 20000 characters."
    },
    "summary_of_strengths": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 3,
        "description": "What are the major reasons to publish this paper at a selective *ACL venue? These could include novel and useful methodology, insightful empirical results or theoretical analysis, clear organization of related literature, or any other reason why interested readers of *ACL papers may find the paper useful. Maximum length 20000 characters."
    },
    "summary_of_weaknesses": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 4,
        "description": "What are the concerns that you have about the paper that would cause you to favor prioritizing other high-quality papers that are also under consideration for publication? These could include concerns about correctness of the results or argumentation, limited perceived impact of the methods or findings (note that impact can be significant both in broad or in narrow sub-fields), lack of clarity in exposition, or any other reason why interested readers of *ACL papers may gain less from this paper than they would from other papers under consideration. Where possible, please number your concerns so authors may respond to them individually, and mark the points where a convincing response could lead you to reconsider your assessment. Maximum length 20000 characters. \n\n If the paper is a resubmission, please discuss whether previous feedback has been adequately addressed (revision notes should be in the submission under 'explanation of revisions PDF')."
    },
    "comments_suggestions_and_typos": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 5,
        "description": "If you have any comments to the authors about how they may improve their paper, other than addressing the concerns above, please list them here.\n Maximum length 20000 characters."
    },
    "confidence": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5,
                        "description": "5 = Positive that my evaluation is correct. I read the paper very carefully and am familiar with related work."
                    },
                    {
                        "value": 4,
                        "description": "4 = Quite sure. I tried to check the important points carefully. It's unlikely, though conceivable, that I missed something that should affect my ratings."
                    },
                    {
                        "value": 3,
                        "description": "3 =  Pretty sure, but there's a chance I missed something. Although I have a good feel for this area in general, I did not carefully check the paper's details, e.g., the math or experimental design."
                    },
                    {
                        "value": 2,
                        "description": "2 =  Willing to defend my evaluation, but it is fairly likely that I missed some details, didn't understand some central points, or can't be sure about the novelty of the work."
                    },
                    {
                        "value": 1,
                        "description": "1 = Not my area, or paper is very hard to understand. My evaluation is just an educated guess."
                    }
                ],
                "optional": False,
                "type": "integer"
            }
        },
        "order": 6
    },
    "soundness": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5.0,
                        "description": "5 = Excellent: This study is one of the most thorough I have seen, given its type."
                    },
                    {
                        "value": 4.5,
                        "description": "4.5 "
                    },
                    {
                        "value": 4.0,
                        "description": "4 = Strong: This study provides sufficient support for all of its claims. Some extra experiments could be nice, but not essential."
                    },
                    {
                        "value": 3.5,
                        "description": "3.5 "
                    },
                    {
                        "value": 3.0,
                        "description": "3 = Acceptable: This study provides sufficient support for its main claims. Some minor points may need extra support or details."
                    },
                    {
                        "value": 2.5,
                        "description": "2.5 "
                    },
                    {
                        "value": 2.0,
                        "description": "2 = Poor: Some of the main claims are not sufficiently supported. There are major technical/methodological problems."
                    },
                    {
                        "value": 1.5,
                        "description": "1.5 "
                    },
                    {
                        "value": 1.0,
                        "description": "1 = Major Issues: This study is not yet sufficiently thorough to warrant publication or is not relevant to ACL."
                    }
                ],
                "optional": False,
                "type": "float"
            }
        },
        "order": 7,
        "description": "Given that this is a short/long paper, is it sufficiently sound and thorough? Does it clearly state scientific claims and provide adequate support for them? For experimental papers: consider the depth and/or breadth of the research questions investigated, technical soundness of experiments, methodological validity of evaluation. For position papers, surveys: consider whether the current state of the field is adequately represented and main counter-arguments acknowledged. For resource papers: consider the data collection methodology, resulting data & the difference from existing resources are described in sufficient detail."
    },
	"excitement": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5.0,
                        "description": "5 = Highly Exciting: I would recommend this paper to others and/or attend its presentation in a conference."
                    },
                    {
                        "value": 4.5,
                        "description": "4.5"
                    },
                    {
                        "value": 4.0,
                        "description": "4 = Exciting: I would mention this paper to others and/or make an effort to attend its presentation in a conference."
                    },
                    {
                        "value": 3.5,
                        "description": "3.5"
                    },
                    {
                        "value": 3.0,
                        "description": "3 = Interesting: I might mention some points of this paper to others and/or attend its presentation in a conference if there's time."
                    },
                    {
                        "value": 2.5,
                        "description": "2.5"
                    },
                    {
                        "value": 2.0,
                        "description": "2 = Potentially Interesting: this paper does not resonate with me, but it might with others in the *ACL community."
                    },
                    {
                        "value": 1.5,
                        "description": "1.5"
                    },
                    {
                        "value": 1.0,
                        "description": "1 = Not Exciting: this paper does not resonate with me, and I don't think it would with others in the *ACL community (e.g. it is in no way related to computational processing of language)."
                    }
                ],
                "optional": False,
                "type": "float"
            }
        },
        "order": 7,
        "description": "How exciting is this paper for you? Excitement is SUBJECTIVE, and does not necessarily follow what is popular in the field. We may perceive papers as transformational/innovative/surprising, e.g. because they present conceptual breakthroughs or evidence challenging common assumptions/methods/datasets/metrics. We may be excited about the possible impact of the paper on some community (not necessarily large or our own), e.g. lowering barriers, reducing costs, enabling new applications. We may be excited for papers that are relevant, inspiring, or useful for our own research. These factors may combine in different ways for different reviewers."
    },    
    "overall_assessment": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5.0,
                        "description": "5 = Consider for Award: I think this paper could be considered for an outstanding paper award at an *ACL conference (up to top 2.5% papers)."
                    },
                    {
                        "value": 4.5,
                        "description": "4.5 = Borderline Award"
                    },
                    {
                        "value": 4.0,
                        "description": "4 = Conference: I think this paper could be accepted to an *ACL conference."
                    },
                    {
                        "value": 3.5,
                        "description": "3.5 = Borderline Conference"
                    },
                    {
                        "value": 3.0,
                        "description": "3 = Findings: I think this paper could be accepted to the Findings of the ACL."
                    },
                    {
                        "value": 2.5,
                        "description": "2.5 = Borderline Findings"
                    },
                    {
                        "value": 2.0,
                        "description": "2 = Resubmit next cycle: I think this paper needs substantial revisions that can be completed by the next ARR cycle."
                    },
                    {
                        "value": 1.5,
                        "description": "1.5 = Resubmit after next cycle: I think this paper needs substantial revisions that cannot be completed by the next ARR cycle."
                    },
                    {
                        "value": 1.0,
                        "description": "1 = Do not resubmit: this paper has to be fully redone, or it is not relevant to the *ACL community (e.g. it is in no way related to computational processing of language)."
                    }
                ],
                "optional": False,
                "type": "float"
            }
        },
        "order": 9,
        "description": "If this paper was committed to an *ACL conference, do you believe it should be accepted? If you recommend conference, Findings and or even award consideration, you can still suggest minor revisions (e.g. typos, non-core missing refs, etc.).\n\n Outstanding papers should be either fascinating, controversial, surprising, impressive, or potentially field-changing. Awards will be decided based on the camera-ready version of the paper. ACL award policy: https://www.aclweb.org/adminwiki/index.php/ACL_Conference_Awards_Policy \n\n Main vs Findings papers: the main criteria for Findings are soundness and reproducibility. Conference recommendations may also consider novelty, impact and other factors."
    },
    "best_paper_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 11,
        "description": "If your overall assessment for this paper is either 'Consider for award' or 'Borderline award', please briefly describe why."
    },
    "limitations_and_societal_impact": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 12,
        "description": "Have the authors adequately discussed the limitations and potential positive and negative societal impacts of their work? If not, please include constructive suggestions for improvement. Authors should be rewarded rather than punished for being up front about the limitations of their work and any potential negative societal impact. You are encouraged to think through whether any critical points are missing and provide these as feedback for the authors. Consider, for example, cases of exclusion of user groups, overgeneralization of findings, unfair impacts on traditionally marginalized populations, bias confirmation, under- and overexposure of languages or approaches, and dual use (see Hovy and Spruit, 2016, for examples of those). Consider who benefits from the technology if it is functioning as intended, as well as who might be harmed, and how. Consider the failure modes, and in case of failure, who might be harmed and how."
    },
    "ethical_concerns": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string",
                "default": "There are no concerns with this submission"
            }
        },
        "order": 13,
        "description": "Please review the ACL code of ethics (https://www.aclweb.org/portal/content/acl-code-ethics) and the ARR checklist submitted by the authors in the submission form. If there are ethical issues with this paper, please describe them and the extent to which they have been acknowledged or addressed by the authors. Otherwise, enter None."
    },
    "needs_ethics_review": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": True,
                "type": "string"
            }
        },
        "order": 14,
        "description": "Should this paper be sent for an in-depth ethics review? Before you answer this question, please refer to https://aclrollingreview.org/ethics-flagging-guidelines/ for guidelines on what papers should and shouldn't be flagged. If your answer is yes, then ensure you have explained why in the question above, and we will try to ensure that it receives a separate ethics review."
    },
    "reproducibility": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5,
                        "description": "5 = They could easily reproduce the results."
                    },
                    {
                        "value": 4,
                        "description": "4 = They could mostly reproduce the results, but there may be some variation because of sample variance or minor variations in their interpretation of the protocol or method."
                    },
                    {
                        "value": 3,
                        "description": "3 = They could reproduce the results with some difficulty. The settings of parameters are underspecified or subjectively determined, and/or the training/evaluation data are not widely available."
                    },
                    {
                        "value": 2,
                        "description": "2 = They would be hard pressed to reproduce the results: The contribution depends on data that are simply not available outside the author's institution or consortium and/or not enough details are provided."
                    },
                    {
                        "value": 1,
                        "description": "1 = They would not be able to reproduce the results here no matter how hard they tried."
                    }
                ],
                "optional": False,
                "type": "integer"
            }
        },
        "order": 15,
        "description": "Is there enough information in this paper for a reader to reproduce the main results, use results presented in this paper in future work (e.g., as a baseline), or build upon this work?"
    },
    "datasets": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5,
                        "description": "5 = Enabling: The newly released datasets should affect other people's choice of research or development projects to undertake."
                    },
                    {
                        "value": 4,
                        "description": "4 = Useful: I would recommend the new datasets to other researchers or developers for their ongoing work."
                    },
                    {
                        "value": 3,
                        "description": "3 = Potentially useful: Someone might find the new datasets useful for their work."
                    },
                    {
                        "value": 2,
                        "description": "2 = Documentary: The new datasets will be useful to study or replicate the reported research, although for other purposes they may have limited interest or limited usability. (Still a positive rating)"
                    },
                    {
                        "value": 1,
                        "description": "1 = No usable datasets submitted."
                    }
                ],
                "optional": False,
                "type": "integer"
            }
        },
        "order": 16,
        "description": "If the authors state (in anonymous fashion) that datasets will be released, how valuable will they be to others?"
    },
    "software": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5,
                        "description": "5 = Enabling: The newly released software should affect other people's choice of research or development projects to undertake."
                    },
                    {
                        "value": 4,
                        "description": "4 = Useful: I would recommend the new software to other researchers or developers for their ongoing work."
                    },
                    {
                        "value": 3,
                        "description": "3 = Potentially useful: Someone might find the new software useful for their work."
                    },
                    {
                        "value": 2,
                        "description": "2 = Documentary: The new software will be useful to study or replicate the reported research, although for other purposes it may have limited interest or limited usability. (Still a positive rating)"
                    },
                    {
                        "value": 1,
                        "description": "1 = No usable software released."
                    }
                ],
                "optional": False,
                "type": "integer"
            }
        },
        "order": 17,
        "description": "If the authors state (in anonymous fashion) that their software will be available, how valuable will it be to others?"
    },
    "Knowledge_of_or_educated_guess_at_author_identity": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I learned it orthogonally to the review process ",
                    "Yes, I learned it during review process (e.g. checking literature)",
                    "I can guess from the content of the submission",
                    "No, I do not have even an educated guess about author identity"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "order": 18,
        "description": "Do you think you know the author(s) of this paper (at least one author name or affiliation)?"
    },
    "secondary_reviewer": {
        "value": {
            "param": {
            "type": "profile{}",
            "regex": "^~\\S+$|([a-z0-9_\\-\\.]{1,}@[a-z0-9_\\-\\.]{2,}\\.[a-z]{2,},){0,}([a-z0-9_\\-\\.]{1,}@[a-z0-9_\\-\\.]{2,}\\.[a-z]{2,})",
            "optional": True
            }
        },
        "description": "[OPTIONAL] If another person contributed significantly to this review, please indicate their OpenReview profile ID here. If they do not have a profile, please ask them to create one. Note that only EICs, SAEs, and AEs can see this field - other reviewers cannot. You can also use the new 'declare secondary reviewer' button, which will allow the secondary reviewer to have read-only access to author response, so that it is easier for them to check whether the review needs updating (see https://aclrollingreview.org/reviewerguidelines#secondary-reviewer).",
        "order": 26
    },
    "publication_ethics_policy_compliance": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "I did not use any generative AI tools for this review",
                    "I used a privacy-preserving tool exclusively for the use case(s) approved by PEC policy, such as language edits",
                    "I used the Revas tool to check for review issues (https://revas.mbzuai.ac.ae)"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "order": 27,
        "description": "The reviewers (the primary and, if applicable, the secondary reviewer) certify that the review accurately reflects their assessment of the submission, and complies  with the ACL publication ethics policy (https://www.aclweb.org/adminwiki/index.php/ACL_Policy_on_Publication_Ethics#Reviewing). The reviewers have read the paper fully and drafted the content and argumentation of the review without the use of generative AI, or only in cases allowed by the policy (such as language checks). If AI was used in the allowed cases, the reviewers certify that neither the submission materials nor review content were submitted to any third-party services that could retain it."
    },
    "paper_matching_feedback": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "This work aligns well with both my expertise and interests",
                    "This work is within my expertise, but not my top choice if there was bidding",
                    "This work is too far out of my technical expertise",
                    "This work is too far from my application/domain expertise or language(s)",
                    "The core goals/premises of this work aren't aligned with mine",
                    "This work does not match my current research interests",
                    "Other"
                ],
                "optional": True,
                "type": "string[]"
            }
        },
        "order": 28,
        "description": "[OPTIONAL] This field is only used for improving the paper-reviewer matching at ARR. It is shown to the chairs, but not to the authors. If this wasn't a good match for you, please indicate why:"
    }
}

arr_metareview_content = {
    "metareview" : {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 1,
        "description": "Your metareview should follow the ARR metareview guidelines: https://aclrollingreview.org/acguidelines#-task-5-meta-review \n\n Describe what this paper is about. This should help SACs at publication venues understand what sessions the paper might fit in. Maximum 5000 characters. You can add  formatting using Markdown and formulas using LaTeX (see https://openreview.net/faq) "
    },
    "summary_of_reasons_to_publish": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 2,
        "description": "What are the major reasons to publish this paper at a *ACL venue? This should help SACs at publication venues understand why they might want to accept the paper. Maximum 5000 characters."
    },
    "summary_of_suggested_revisions": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 3,
        "description": "What revisions could the authors make to the research and the paper that would improve it? This should help authors understand the reviews in context, and help them plan any future resubmission. Maximum 5000 characters.\n\n For resubmissions, please consider the revisions taken in response to previous reviews and follow the guidelines: https://aclrollingreview.org/acguidelines#-preparing-a-meta-review-for-resubmissions"
    },
    "overall_assessment": {
        "description": "If this paper was committed to an *ACL conference, do you believe it should be accepted? If you recommend conference, Findings and or even award consideration, you can still suggest minor revisions (e.g. typos, non-core missing refs, etc.).\n\n Outstanding papers should be either fascinating, controversial, surprising, impressive, or potentially field-changing. Awards will be decided based on the camera-ready version of the paper. ACL award policy: https://www.aclweb.org/adminwiki/index.php/ACL_Conference_Awards_Policy \n\n Main vs Findings papers: the main criteria for Findings are soundness and reproducibility. Conference recommendations may also consider novelty, impact and other factors.",
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5.0,
                        "description": "5 = Consider for Award: I think this paper could be considered for an outstanding paper award at an *ACL conference (up to top 2.5% papers)."
                    },
                    {
                        "value": 4.5,
                        "description": "4.5 = Borderline Award"
                    },
                    {
                        "value": 4.0,
                        "description": "4 = Conference: I think this paper could be accepted to an *ACL conference."
                    },
                    {
                        "value": 3.5,
                        "description": "3.5 = Borderline Conference"
                    },
                    {
                        "value": 3.0,
                        "description": "3 = Findings: I think this paper could be accepted to the Findings of the ACL."
                    },
                    {
                        "value": 2.5,
                        "description": "2.5 = Borderline Findings"
                    },
                    {
                        "value": 2.0,
                        "description": "2 = Resubmit next cycle: I think this paper needs substantial revisions that can be completed by the next ARR cycle."
                    },
                    {
                        "value": 1.5,
                        "description": "1.5 = Resubmit after next cycle: I think this paper needs substantial revisions that cannot be completed by the next ARR cycle."
                    },
                    {
                        "value": 1.0,
                        "description": "1 = Do not resubmit: this paper has to be fully redone, or it is not relevant to the *ACL community (e.g. it is in no way related to computational processing of language)."
                    }
                ],
                "optional": False,
                "type": "float"
            }
        },
        "order": 4
    },
    "best_paper_ae_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "input": "textarea",
                "markdown": True,
                "type": "string"
            }
        },
        "order": 5,
        "description": "If your overall assessment for this paper is either 'Consider for award' or 'Borderline award', please briefly describe why."
    },
    "suggested_venues": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "order": 6,
        "description": "If you can think of other conferences or workshops that would be a good match for this paper, please indicate them here."
    },    
    "ethical_concerns": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "type": "string",
                "default": "There are no concerns with this submission"
            }
        },
        "order": 8,
        "description": "Independent of your judgement of the quality of the work, please review the ACL code of ethics (https://www.aclweb.org/portal/content/acl-code-ethics) and list any ethical concerns related to this paper. Maximum length 2000 characters. Otherwise, enter None"
    },
    "needs_ethics_review": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": True,
                "type": "string"
            }
        },
        "order": 9,
        "description": "Should this paper be sent for an in-depth ethics review? If so, why? Please refer to https://aclrollingreview.org/ethics-flagging-guidelines/ for guidelines on what papers should and shouldn't be flagged. Ideally, you will have flagged all ethical issues at the completion of AC checklist. This question should only be used as a last resort for papers that somehow were missed by both ACs and reviewers. At this stage it is too late for such papers to be reviewed by the ethics reviewers in this review cycle, and we are currently developing a process for handling such papers."
    },
    "author_identity_guess": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    {
                        "value": 5,
                        "description": "5 = From a violation of the anonymity-window or other double-blind-submission rules, I know/can guess at least one author's name."
                    },
                    {
                        "value": 4,
                        "description": "4 = From an allowed pre-existing preprint or workshop paper, I know/can guess at least one author's name."
                    },
                    {
                        "value": 3,
                        "description": "3 = From the contents of the submission itself, I know/can guess at least one author's name."
                    },
                    {
                        "value": 2,
                        "description": "2 = From social media/a talk/other informal communication, I know/can guess at least one author's name."
                    },
                    {
                        "value": 1,
                        "description": "1 = I do not have even an educated guess about author identity."
                    }
                ],
                "optional": False,
                "type": "integer"
            }
        },
        "order": 10,
        "description": "Do you know the author identity or have an educated guess?"
    },
    "great_reviews": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "order": 11,
        "description": "Please list the ids of any reviewers who went beyond expectations in terms of providing informative and constructive reviews and discussion, and merit a 'great reviewer' award. For example: jAxb, zZac."
    },
    "poor_reviews": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "order": 12,
        "description": "Please list the ids of any reviewers whose reviews, in your opinion, were so problematic that it makes you question this reviewer's future roles in ARR. For example: jAxb, zZac."
    },
    "reviews_to_remove": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "order": 13,
        "description": "Please list the ids of any reviewers whose reviews had such major issues that the review should be removed from the forum. For example: 'jAxb, zZac'."
    },
    "explanation": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "order": 14,
        "description": "If you find that some reviews were not of sufficiently high quality, please explain why."
    },
   "reported_issues": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "No",
                    "Yes, and I took them into account in my meta-review",
                    "Yes, but I found the author complaints insufficiently justified"
                ],
                "optional": False,
                "type": "string[]"
            }
        },
        "description": "Did the authors report any issues with the reviews? If there are any such reports, they can be seen as replies to the reviews. Please search for 'Review Issue Report' on the forum page.",
        "order": 15
    },
    "note_to_authors": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "order": 16,
        "description": "If the authors submitted a review issue report, and you would like to respond to that, please use the 'Note to authors' field."
    },
    "note_to_chairs": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "order": 17,
        "description": "If you are uncertain about some aspect of your assessment, or have confidential comments on some aspects of the process for this paper, please use this field. It will be shown to the chairs, but not the authors or reviewers."
    },
    "publication_ethics_policy_compliance": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "I did not use any generative AI tools for this review",
                    "I used a privacy-preserving tool exclusively for the use case(s) approved by PEC policy, such as language edits"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "order": 18,
        "description": "I certify that this meta-review complies with the ACL publication ethics policy (https://www.aclweb.org/adminwiki/index.php/ACL_Policy_on_Publication_Ethics#Reviewing). I have read all relevant materials and drafted the content and argumentation of the meta-review by myself. Any policy-compliant uses of generative AI tools (such as language checks to assist a non-native speaker) were only done with a privacy-preserving tool. Neither the submission materials nor review content were submitted to any services that could retain it."
    }        
}    

arr_ethics_review_content = {
    "recommendation": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "type": "string"
            }
        },
        "order": 1,
        "description": "Recommendation."
    },
    "issues": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "1.1 Contribute to society and to human well-being, acknowledging that all people are stakeholders in computing",
                    "1.2 Avoid harm",
                    "1.3 Be honest and trustworthy",
                    "1.4 Be fair and take action not to discriminate",
                    "1.5 Respect the work required to produce new ideas, inventions, creative works, and computing artifacts",
                    "1.6 Respect privacy",
                    "1.7 Honor confidentiality",
                    "2.1 Strive to achieve high quality in both the processes and products of professional work",
                    "2.2 Maintain high standards of professional competence, conduct, and ethical practice",
                    "2.3 Know and respect existing rules pertaining to professional work",
                    "2.4 Accept and provide appropriate professional review",
                    "2.5 Give comprehensive and thorough evaluations of computer systems and their impacts, including analysis of possible risks",
                    "2.6 Perform work only in areas of competence",
                    "2.7 Foster public awareness and understanding of computing, related technologies, and their consequences",
                    "2.8 Access computing and communication resources only when authorized or when compelled by the public good",
                    "2.9 Design and implement systems that are robustly and usably secure",
                    "3.1 Ensure that the public good is the central concern during all professional computing work",
                    "3.2 Articulate, encourage acceptance of, and evaluate fulfillment of social responsibilities by members of the organization or group",
                    "3.3 Manage personnel and resources to enhance the quality of working life",
                    "3.4 Articulate, apply, and support policies and processes that reflect the principles of the Code",
                    "3.5 Create opportunities for members of the organization or group to grow as professionals",
                    "3.6 Use care when modifying or retiring systems",
                    "3.7 Recognize and take special care of systems that become integrated into the infrastructure of society",
                    "4.1 Uphold, promote, and respect the principles of the Code",
                    "4.2 Treat violations of the Code as inconsistent with membership in the ACL",
                    "None"
                ],
                "optional": False,
                "type": "string[]"
            }
        },
        "description": "Please check all relevant aspects of the ACL code of ethics which apply to the paper (either through omission or violation)",
        "order": 2
    },
    "explanation": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "type": "string"
            }
        },
        "order": 3,
        "description": "Detailed explanation of your selection (max. 10000 characters)."
    }
}



arr_reviewer_ac_recognition_task_forum = {
    "title": "Requesting a Letter of Recognition",
    "instructions": "Please add a letter of recognition request to this forum if you want one for this month."
}

arr_reviewer_ac_recognition_task = {
    "request_a_letter_of_recognition":{
        "order": 1,
        "description": "If you want to receive a letter of recognition for your reviewing activities at ARR, please select 'Yes' below",
        "value": {
            "param": {
                "type": "string",
                "enum": ["Yes, please send me a letter of recognition for my service as a reviewer / AE", "No, I do not need a letter of recognition for my service as a reviewer / AE"],
                "input": "radio",
                "optional": False,
            }
        }
    }
}

arr_max_load_task_forum = {
    "title": "Unavailability and Maximum Load Request for Volunteer Service",
    "instructions": "Please complete this form to indicate your (un)availability for reviewing performed as volunteer ARR service. \n\nIf you wish to change your maximum load, please delete your previous request using the trash can icon, refresh the page and submit a new request. Please note that this form only applies to *volunteer* service, and is overridden by applicable author service requirements for authors submitting in a given cycle."
}

arr_voluntary_reviewing_task_forum = {
    "title": "Voluntary Unavailability and Maximum Load Request",
    "instructions": "Please complete this form to indicate your maximum load for voluntary reviewing for this cycle, or your (un)availability for voluntary reviewing. If you wish to change your maximum load, please delete your previous request using the trash icon, refresh the page and submit a new request.\n\n**This will be overridden with the mandatory reviewing load if you submit at least one paper in this cycle and are qualified to review.**"
}

arr_voluntary_meta_reviewing_task_forum = {
    "title": "Voluntary Unavailability and Maximum Load Request",
    "instructions": "Please complete this form to indicate your maximum load for voluntary meta-reviewing for this cycle, or your (un)availability for voluntary meta-reviewing. If you wish to change your maximum load, please delete your previous request using the trash icon, refresh the page and submit a new request.\n\n**This will be overridden with the mandatory meta-reviewing load if you submit at least one paper in this cycle and are qualified to meta-review.**"
}

arr_max_load_task = {
    "maximum_load_this_cycle": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [0, 4, 5, 6, 7, 8],
                "optional": False,
                "type": "integer",
            }
        },
        "description": "Enter your maximum reviewing load for papers in this cycle. This refers only to the specific role mentioned at the top of this page. A load of '0' indicates you are unable to review new submissions. \n\n This form is only for preferences expressed for **volunteer** service roles. If you are an author in a given cycle, you are required to contribute to the review process if asked, and preferences expressed in this form will be overridden for that cycle according to the information in the author registration form. If you believe you should be exempt you must provide a suitable reason in the author registration form. For details of suitable reasons for exemption see: https://aclrollingreview.org/exemptions2025",
        "order": 1,
    },
    "maximum_load_this_cycle_for_resubmissions": {
        "value": {
            "param": {
                "input": "radio",
                "enum": ["Yes", "No"],
                "optional": False,
                "type": "string",
            }
        },
        "description": "Are you able to review resubmissions of papers you previously reviewed? (even if you answered '0' to the previous question)",
        "order": 2,
    },
    "next_available_month": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "January",
                    "February",
                    "March",
                    "April",
                    "May",
                    "June",
                    "July",
                    "August",
                    "September",
                    "October",
                    "November",
                    "December",
                ],
                "optional": True,
                "type": "string",
            }
        },
        "description": "If you are going to be unavailable for an extended period of time, please indicate the next month that you will be available.",
        "order": 4,
    },
    "next_available_year": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [datetime.today().year + i for i in range(5)],
                "optional": True,
                "type": "integer",
            }
        },
        "description": "If you are going to be unavailable for an extended period of time, please fill out the next year, in combination with the previously filled out month, that you will be available.",
        "order": 5,
    }
}

arr_reviewer_max_load_task = deepcopy(arr_max_load_task)

arr_reviewer_max_load_task["meta_data_donation"] = {
    "value": {
        "param": {
            "input": "radio",
            "enum": [
                "Yes, I consent to donating anonymous metadata of my review for research.",
                "No, I do not consent to donating anonymous metadata of my review for research."
            ],
            "type": "string",
        }
    },
    "description": "Do you agree for the anonymized metadata associated with your reviews produced in this cycle to be included in a publicly available dataset? This dataset WILL include scores, anonymized paper and reviewer IDs that allow grouping the reviews by paper and by reviewer, as well as meta-review decisions and other numerical and categorical metadata. This dataset WILL NOT include any textual or uniquely attributable data like names, submission titles and texts, review texts, author responses, etc.",
    "order": 3
}

arr_ac_max_load_task = deepcopy(arr_max_load_task)
arr_ac_max_load_task["maximum_load_this_cycle"] = {
        "value": {
            "param": {
                "input": "radio",
                "enum": [0, 6, 7, 8, 9, 10, 11, 12],
                "optional": False,
                "type": "integer",
            }
        },
        "description": "Enter your maximum reviewing load for papers in this cycle. This refers only to the specific role mentioned at the top of this page. A load of '0' indicates you are unable to review new submissions.",
        "order": 1,
    }
arr_ethics_max_load_task = deepcopy(arr_max_load_task)
arr_ethics_max_load_task["maximum_load_this_cycle"] = {
        "value": {
            "param": {
                "input": "radio",
                "enum": [0, 1, 2, 3, 4, 5, 6, 7, 8],
                "optional": False,
                "type": "integer",
            }
        },
        "description": "Enter your maximum reviewing load for papers in this cycle. This refers only to the specific role mentioned at the top of this page. A load of '0' indicates you are unable to review new submissions.",
        "order": 1,
    }

arr_sac_max_load_task = deepcopy(arr_max_load_task)
del arr_sac_max_load_task["maximum_load_this_cycle_for_resubmissions"]
del arr_sac_max_load_task["maximum_load_this_cycle"]
arr_sac_max_load_task['availability_this_cycle'] = {
    "value": {
        "param": {
        "input": "radio",
        "enum": [
            "I confirm that I will serve as SAC in this cycle, with the review load shared equally with other SACs (computed per track in conference-associated cycles).",
            "I will NOT be able to serve as SAC in this cycle"
        ],
        "optional": False,
        "type": "string"
        }
    },
    "order": 1,
    "description": "Please confirm your availability to be an SAC with the options below:"
}

arr_reviewer_emergency_load_task_forum = {
    "title": "Emergency Reviewing Form",
    "instructions": "Use the form below to opt in as an emergency reviewer. Your new maximum load will be made immediately available to the editors.\n\nTo edit your agreement, please click the trash can button in the top right corner of your submitted form, refresh the page, and submit another form indicating your adjusted availability\n\nTo withdraw your agreement, please click the trash can button in the top right corner of your submitted form, refresh the page, and submit another form indicating \"No\" for the \"Emergency Reviewing Agreement\"\n\nThe emergency review due is at the start day and time of the Author response period. This is a hard deadline. You can find the start date and time on https://aclrollingreview.org/dates"
}

arr_reviewer_emergency_load_task = {
    "emergency_reviewing_agreement": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "By selecting Yes, you agree to being an emergency reviewer for this cycle.",
        "order": 1
    },
    "emergency_load": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [0, 1, 2, 3, 4],
                "optional": False,
                "type": "integer",
            }
        },
        "description": "Enter your emergency reviewing load. This will be added to your originally submitted load.",
        "order": 2
    },
    "research_area": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": arr_tracks,
                "optional": True,
                "type": "string[]"
            }
        },
        "description": "Research Areas / Tracks. Select the most relevant research areas / tracks for your expertise",
        "order": 3
    }
}

arr_ac_emergency_load_task_forum = {
    "title": "Emergency Reviewing Form",
    "instructions": "Use the form below to opt in as an emergency area chair. Your new maximum load will be made immediately available to the senior area chairs.\n\nTo edit your agreement, please click the trash can button in the top right corner of your submitted form, refresh the page, and submit another form indicating your adjusted availability.\n\nTo withdraw your agreement, please click the trash can button in the top right corner of your submitted form, refresh the page, and submit another form indicating \"No\" for the \"Emergency Metareviewing Agreement\"",
}

arr_ac_emergency_load_task = {
    "emergency_reviewing_agreement": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "By selecting Yes, you agree to being an emergency reviewer for this cycle.",
        "order": 1
    },
    "emergency_load": {
        "value": {
            "param": {
                "optional": True,
                "type": "integer"
            }
        },
        "description": "Enter your emergency reviewing load. This will be added to your originally submitted load.",
        "order": 2
    },
    "research_area": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": arr_tracks,
                "optional": True,
                "type": "string[]"
            }
        },
        "description": "Research Areas / Tracks. Select the most relevant research areas / tracks for your expertise",
        "order": 3
    }
}


arr_content_license_task_forum = {
    "title": "Association for Computational Linguistics - Peer Reviewer Content License Agreement",
    "instructions": (
        "If you have not reviewed for the previous ARR cycle, please ignore this task. If you have reviewed, please read and decide whether to transfer the license to your reviewing data for this iteration of ARR.\n\n"
        "***DISCLAIMER***\n\n"
        "Your participation is strictly voluntary. By transferring this license you grant ACL the right to distribute the text of your review. In particular, we may include your review text, and scores, the revision history of a review, and author-flagged review issues in research datasets without revealing the OpenReview identifier that produced the review. Keep in mind that as with any text, your identity might be approximated using author profiling techniques with potential implications for your personal reputation. Only reviews and meta-reviews for accepted papers or donated papers after a two year grace period will be eventually made publicly available. The authors of the papers will have to agree to the release of the textual review data associated with their papers.\n\n"
        "Name of the ACL Conference: previous ARR cycle\n\n"
        "**Introduction**\n"
        "This Peer Reviewer Content License Agreement (“Agreement”) is entered into between the Association for Computational Linguistics (“ACL”) and the Peer Reviewer listed above in connection with content developed and contributed by Peer Reviewer during the peer review process (referred as “Peer Review Content”). In exchange of adequate consideration, ACL and the Peer Reviewer agree as follows:\n\n"
        "**Section 1: Grant of License**\n"
        "Peer Reviewer grants ACL a worldwide, irrevocable, and royalty-free license to use the Peer Review Content developed and prepared by Peer Reviewer in connection with the peer review process for the ACL Conference listed above, including but not limited to text, review form scores and metadata, charts, graphics, spreadsheets, the before- and after-rebuttal versions of the review text and scores, author-flagged review issues and any other materials according to the following terms:\n"
        "A. For Peer Review Content associated with papers accepted for publication or upon the passing of two years from the date of submission, whichever event occurs first, and subject to the Authors permission, ACL may reproduce, publish, distribute, prepare derivative work, and otherwise make use of the Peer Review Content, and to sub-license the Peer Review Content to the public according to terms of the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.\n"
        "B. For Peer Review Content associated with papers not permitted for publication by the Authors, ACL may use the Peer Review Content for internal research, program analysis, and record- keeping purposes. Notwithstanding the foregoing, the Parties acknowledge and agree that this Agreement does not transfer to ACL the ownership of any proprietary rights pertaining to the Peer Review Content, and that Peer Review retains respective ownership in and to the Peer Review Content.\n\n"
        "**Section 2: Attribution and Public Access License**\n"
        "A.The Parties agree that for purpose of administering the public access license, ACL will be identified as the licensor of the Content with the following copyright notice: Copyright © 2026 administered by the Association for Computational Linguistics (ACL) on behalf of ACL content contributors: ______________ (list names of peer reviewers who wish to be attributed), and other contributors who wish to remain anonymous. Content displayed on this webpage is made available under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License. B.In the event Peer Reviewer intends to modify the attribution displayed in connection with the copyright notice above, ACL will use reasonable efforts to modify the copyright notice after receipt of Peer Reviewer’s written request. Notwithstanding the foregoing, Peer Reviewer acknowledges and agrees that any modification in connection with attribution will not be retroactively applied. C.The Parties understand and acknowledge that the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License is irrevocable once granted unless the licensee breaches the public access license terms.\n\n"
        "**Section 3: Warranty**\n"
        "Peer Reviewer represents and warrants that the Content is Peer Reviewer’s original work and does not infringe on the proprietary rights of others. Peer Reviewer further warrants that he or she has obtained all necessary permissions from any persons or organizations whose materials are included in the Content, and that the Content includes appropriate citations that give credit to the original sources.\n\n"
        "**Section 4: Legal Relationship**\n"
        "The Parties agree that this Agreement is not intended to create any joint venture, partnership, or agency relationship of any kind; and both agree not to contract any obligations in the name of the other.\n\n"
    )
}

arr_content_license_task = {
    "attribution": {
        "order": 1,
        "description": "Unless the peer reviewer elects to be attributed according to Section 2, the peer reviewer’s name will not be identified in connection with publication of the Peer Review Content. If you wish to be attributed, please check the box below. ATTENTION: this will allow you to get credit for your reviews, but it will also DEANONYMIZE your reviews. Please select after careful consideration.",
         "value": {
            "param": {
                "type": "string",
                "enum": ["Yes, I wish to be attributed."],
                "input": "radio",
                "optional": True
            }
        }
    },
    "agreement": {
      "description": "By selecting 'I agree' below you confirm that you agree to this license agreement. If you select 'I agree for this cycle and all future cycles until I explicitly revoke my decision', your decision to donate your data will carry over to the next cycle of ARR and your reviewing data will be donated by default. If you change your mind in the future, you have to submit a response to this task in the future cycle to enable the default opt-out behavior again.",
      "order": 2,
      "value": {
            "param": {
                "type": "string",
                "enum": [
                    "I agree",
                    "I agree for this cycle and all future cycles until I explicitly revoke my decision",
                    "I do not agree"
                ],
                "input": "radio",
                "optional": False
            }
        }
    }
}

arr_metareview_license_task_forum = {
    "title": "Association for Computational Linguistics - Meta-reviewer Content License Agreement",
    "instructions": "If you have not meta-reviewed for this cycle, please ignore this task. If you have meta-reviewed, please read and decide whether to transfer the license to your meta-reviewing data for this iteration of ARR.\n\n*** DISCLAIMER ***\nYour participation is strictly voluntary. By transferring this license you grant ACL the right to distribute the text of your review. In particular, we may include your review text and scores in research datasets without revealing the OpenReview identifier that produced the review. Keep in mind that as with any text, your identity might be approximated using author profiling techniques. Only reviews for accepted papers will be eventually made publicly available. The authors of the papers will have to agree to the release of the textual review data associated with their papers.\n\nThis Meta-reviewer Content License Agreement (“Agreement”) is entered into between the Association for Computational Linguistics (“ACL”) and the Meta-reviewer listed above in connection with content developed and contributed by meta-reviewer during the peer review process (referred as “Meta-review Content”). In exchange of adequate consideration, ACL and the Meta-reviewer agree as follows:\n\nSection 1: Grant Of License\nMeta-reviewer grants ACL a worldwide, irrevocable, and royalty-free license to use the Meta-review Content developed and prepared by meta-reviewer in connection with the peer review process for the ACL Conference listed above, including but not limited to text, review form scores and metadata, charts, graphics, spreadsheets, and any other materials according to the following terms: A. For Meta-review Content associated with papers accepted for publication, and subject to the Authors permission, ACL may reproduce, publish, distribute, prepare derivative work, and otherwise make use of the Meta-review Content, and to sub-license the Meta-review Content to the public according to terms of the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License. B. For Meta-review Content associated with papers not accepted for publication, ACL may use the Meta-review Content for internal research, program analysis, and record- keeping purposes. Notwithstanding the foregoing, the Parties acknowledge and agree that this Agreement does not transfer to ACL the ownership of any proprietary rights pertaining to the Meta-review Content, and that Meta-reviewer retains respective ownership in and to the Meta-review Content.\n\nSection 2 Attribution and Public Access License\nA.The Parties agree that for purpose of administering the public access license, ACL will be identified as the licensor of the Content with the following copyright notice: Copyright © 2022 administered by the Association for Computational Linguistics (ACL) on behalf of ACL content contributors: ______________ (name of meta-reviewer who wishes to be attributed), and other contributors who wish to remain anonymous. Content displayed on this webpage is made available under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License. B.In the event Meta-reviewer intends to modify the attribution displayed in connection with the copyright notice above, ACL will use reasonable efforts to modify the copyright notice after receipt of Meta-reviewer’s written request. Notwithstanding the foregoing, Meta-reviewer acknowledges and agrees that any modification in connection with attribution will not be retroactively applied. C.The Parties understand and acknowledge that the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License is irrevocable once granted unless the licensee breaches the public access license terms.\n\nSection 3 Warranty\nMeta-reviewer represents and warrants that the Content is Meta-reviewer’s original work and does not infringe on the proprietary rights of others. Meta-reviewer further warrants that he or she has obtained all necessary permissions from any persons or organizations whose materials are included in the Content, and that the Content includes appropriate citations that give credit to the original sources.\n\nSection 4 Legal Relationship\nThe Parties agree that this Agreement is not intended to create any joint venture, partnership, or agency relationship of any kind; and both agree not to contract any obligations in the name of the other."
}

arr_metareview_license_task = {
    "attribution": {
        "order": 1,
        "description": "Unless the meta-reviewer elects to be attributed according to Section 2, the meta-reviewer’s name will not be identified in connection with publication of the Meta-review Content. If you wish to be attributed, please check the box below. ATTENTION: this will allow you to get credit for your reviews, but it will also DEANONYMIZE your reviews. Please select after careful consideration.",
         "value": {
            "param": {
                "type": "string",
                "enum": ["Yes, I wish to be attributed."],
                "input": "radio",
                "optional": True
            }
        }
    },
    "agreement": {
      "description": "By selecting 'I agree' below you confirm that you agree to this license agreement.",
      "order": 2,
      "value": {
            "param": {
                "type": "string",
                "enum": [
                    "I agree",
                    "I do not agree"
                ],
                "input": "radio",
                "optional": False
            }
        }
    }
}

arr_registration_task_forum = {
    "title": "Registration for Volunteer Service at ARR",
    "instructions": "Please check below points and verify that you provided the required pieces of information in your OpenReview profile. \nYou can view and edit your profile at https://openreview.net/profile\n\n You can curate the list of your past work indicative of your expertise by going to this cycle's console, clicking on the tasks tab and clicking \"Expertise Selection\"",
}

arr_registration_task = {
    "are_you_a_student": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I am a Bachelors student, or an earlier education stage.",
                    "Yes, I am a Masters student.",
                    "Yes, I am a Doctoral student.",
                    "No, I am not a student."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "We collect this information because sometimes it is unclear from OpenReview profiles.",
        "order": 7
    },
    "what_is_your_highest_level_of_completed_education": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Bachelors or earlier",
                    "Masters",
                    "Doctorate"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "We collect this information because sometimes it is unclear from OpenReview profiles.",
        "order": 8
    },
    "confirm_you_are_qualified_to_review": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I meet the ARR requirements to be a reviewer.",
                    "No, I do not meet the ARR requirements to be a reviewer."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "The ARR requirements for reviewers depend on both publications and career stage. Those who have obtained their PhDs and/or have senior academic positions (postdoc/faculty), automatically qualify if they have at least two papers in main ACL events or Findings or major ML venues. Doctoral students (but not bachelor and master students), as well as industry researchers with at least a Masters degree, automatically qualify if they have at least 2 ACL or ML conference publications and a total of >= 3 publications in total. Those who do not automatically qualify by these criteria can serve as secondary reviewers, mentored by a qualified primary reviewer (see https://aclrollingreview.org/reviewerguidelines#secondary-reviewer). \n\n Venues considered 'main ACL' are: ACL, CL, CoLing, CoNLL, EACL, EMNLP, HLT, IJCNLP / AACL, LREC, NAACL, TACL, *SEM. Major ML venues we consider are: AAAI, COLM, CVPR, ECCV, FAccT, ICCV, ICLR, ICML, IJCAI, JAIR, JMLR, NeurIPS, TMLR, TPAMI. Note, we will check that your response matches online records. Having your self-reported status helps us identify issues with available data.",
        "order": 9
    },
    "confirm_your_profile_has_past_domains": {
        "description": "I confirm that I have specified in my OpenReview profile the full history of domains I am now and previously was affiliated with.",
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "Yes"
                ],
                "input": "checkbox",
                "optional": False
            }
        },
        "order": 10
    },
    "confirm_your_profile_has_all_email_addresses": {
        "description": "I confirm that I have specified in my OpenReview profile all (professional) email addresses I now use and have used before.",
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "Yes"
                ],
                "input": "checkbox",
                "optional": False
            }
        },
        "order": 11
    },
    "indicate_your_research_areas": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": arr_tracks,
                "optional": False,
                "type": "string[]"
            }
        },
        "description": "Please select the most relevant research areas / tracks for your expertise. Note: we will try to find optimal matches, given the available information, but we cannot guarantee that everyone's preferences would be satisfied. You will be able to provide feedback on paper-reviewer matching in the review form.",
        "order": 13
    },
    "contribution_types": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": contribution_types,
                "optional": False,
                "type": "string[]"
            }
        },
        "description": "Please indicate what types of contributions you are overall interested in reviewing.",
        "order": 14
    },
    "indicate_your_languages": {
        "value": {
            "param": {
                "optional": True,
                "type": "string[]",
                "input": "select",
                "enum": iso_639_1_languages
            }
        },
        "description": "If you have expertise in any natural languages, select them here. This form supports languages in the ISO 639-1 standard.",
        "order": 15
    },
    "other_languages": {
        "value": {
            "param": {
                "optional": True,
                "type": "string"
            }
        },
        "description": "If a language you have expertise in is not listed above, list it here.",
        "order": 16
    },
    "confirm_your_openreview_profile_contains_a_DBLP_link": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "My OpenReview profile contains a link to my DBLP profile with just my papers.",
                    "My OpenReview profile contains a link to my DBLP profile, but it also includes other peoples' publications.",
                    "My DBLP profile cannot be added, because it is mixed with other peoples' publications and was already claimed in another OpenReview profile",
                    "N/A: I have no publications listed in DBLP."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you have DBLP listed publications, your OpenReview profile must contain a link to your profile. Since DBLP records are constructed automatically, we also ask you to check and specify whether this profile contains only your own papers.",
        "order": 17
    },
    "confirm_your_openreview_profile_contains_an_ACL_anthology_URL": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "My OpenReview profile contains a link to an ACL Anthology profile with just my papers.",
                    "My OpenReview profile contains a link to an ACL Anthology profile, but it also contains other peoples' publications.",
                    "My ACL Anthology profile cannot be added, because it is mixed with other peoples' publications and was already claimed in another OpenReview profile",
                    "N/A: I have no publications in ACL Anthology."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you have publications listed on ACL Anthology, your OpenReview profile must contain a link to your profile. Since ACL Anthology records are constructed automatically, we also ask you to check and specify whether this profile contains only your own papers.",
        "order": 18
    },
    "confirm_your_openreview_profile_contains_your_ORCID_ID": {
        "description": "If you have any publicly available publications (including preprints), your OpenReview profile must contain a valid ORCID ID. If you maintain a correct record of your publications at ORCID, you may also indicate that (currently only used to study what resources are used in the community).",
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "My OpenReview profile contains a valid ORCID ID.",
                    "My OpenReview profile contains a valid ORCID ID and I maintain a correct record of my publications there.",
                    "N/A: I do not have any publications or preprints."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "order": 19,
    },
    "confirm_your_openreview_profile_contains_your_publication_record": {
        "description": "If you have have any publications (including preprints), please indicate whether you maintain a collection of your work in the Openreview profile. This is optional if your DBLP or Anthology profile is accurate. Otherwise, you must ensure that the list in your OpenReview profile is up-to-date and representative of your expertise. You can import your publications from DBLP and remove those that aren't yours.",
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I maintain a full list of my publications in my OpenReview profile.",
                    "Yes, I maintain a curated list of my publications in my OpenReview profile that is more representative of my expertise.",
                    "No, the publication list in my OpenReview profile is empty or noisy.",
                    "N/A: I do not have any publications or preprints."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "order": 20,
    }
}

dr_types = [
    "Administrative issues",
    "Anonymity",
    "Authorship",
    "Dual/multiple submission",
    "Format",
    "Ethics violations",
    "Lottery",
    "Out of scope",
    "Overall_level",
    "Prior sanctions",
    "Professional conduct",
    "Publication ethics",
    "Resubmission and withdrawal policy",
    "Service obligations",
    "Other"
]

arr_desk_reject_verification = {
    "verification": {
        "order": 1,
        "description": "Indicate whether or not a decision to desk reject this paper has been made or not",
        "value": {
            "param": {
                "type": "string",
                "enum": ["I have checked the potential violation(s) and have decided to either desk reject this submission or decided that no further action is required."],
                "input": "checkbox",
                "optional": False
            }
        }
    },
    "desk_reject_type": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": dr_types,
                "optional": False,
                "type": "string"
            }
        },
        "description": "What kind(s) of issue is this case? Detailed description of possible DR types: \n\n - Administrative issues: e.g. missing or incomplete openreview profiles for authors, missing responsible NLP checklists \n - Anonymity: e.g. deanonymization in text or supplementary materials, preprint pledge violations \n - Authorship: e.g. late/unjustified author changes \n - Dual/multiple submission: e.g. submissions under review elsewhere, duplicate/overlapping submissions \n Ethics violations: e.g. non-consentual data collection (typically identified in ethics review) \n - Format: e.g. page limit circumvention, template violations, limitations missing) \n - Lottery: desk rejects due to insufficient service capacity \n - Overall level: e.g. incomplete, clearly below bar submissions  \n - Prior sanctions: e.g. resubmissions with prior meta-review score ≤ 1.5, authors under sanctions \n - Professional conduct: e.g. authors grossly violating the norms of professional communication with reviewers or chairs  \n - Publication ethics: e.g. plagiarism, thin slicing, undeclared/uncited concurrent related submissions, hallucinated citations, undisclosed AI-generated content, prompt injection, serious misrepresentation in the checklist  \n - Resubmission and withdrawal policy: e.g. undeclared resubmissions, no explanation of revisions, withdrawal policy violation  \n - Scope: out-of-scope submissions  \n - Service obligations: e.g. missing contributor registration forms, replacement contributor not provided after emergency, over-submitting author \n - Others",
        "order": 2
    },    
    "decision": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "This paper should be desk rejected",
                    "This paper should be desk rejected without prejudice",
                    "This paper should NOT be desk rejected"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "If this paper should be desk rejected, are there circumstances that justify waving the resubmission penalty? (i.e. this paper should be allowed to be resubmitted in the following cycle).",
        "order": 3
    },
    "further_relevant_information": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "input": "textarea",
                "markdown": True,
                "maxLength": 2000,
                "type": "string"
            }
        },
        "description": "Any other relevant information (e.g. links to tickets, problematic comments etc.) that you may have.",
        "order": 4
    },
    "referral": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Refer to Publication Ethics Committee",
                    "Refer to Ethics Committee",
                    "Refer to Professional Conduct Committee"
                ],
                "optional": True,
                "type": "string"
            }
        },
        "description": "[Optional] Is this case serious enough to be referred to a dedicated ACL committee? Most desk-reject cases do not raise to this level.",
        "order": 5
    }
}

arr_ae_checklist = {
    "appropriateness": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "This and the following questions help us to identify possible violations for which the paper may be desk rejected without review. \n\n Is the paper appropriate for *CL? ARR is NOT a general machine learning venue: submissions should make a clear contribution to computational processing of natural language.",
        "order": 1
    },
    "appropriateness_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper makes a contribution to computational processing of natural language.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you believe this paper is not relevant for *CL, please explain your reasoning to help the chairs consider the case.",
        "order": 2
    },
    "formatting": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Is the paper properly formatted according to the ACL guidelines? (https://acl-org.github.io/ACLPUB/formatting.html)",
        "order": 3
    },
    "formatting_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper is properly formatted.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you believe this paper is not appropriately formatted (e.g. some text is too small to be legible when printed on A4 paper), please describe the violation to help the chairs consider the case.",
        "order": 4
    },
    "length": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Does the paper have the proper length? Short papers: 4 content pages maximum; Long papers: 8 content pages maximum. Sections on ethical considerations and limitations do not count towards page limit.",
        "order": 5
    },
    "length_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper is within the page limits.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you believe this paper is violating the page limit rules (e.g. appendix contains materials critical to understanding the main paper), please describe the violation to help the chairs consider the case.",
        "order": 6
    },
    "anonymity": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Is the paper properly anonymized?",
        "order": 7
    },
    "anonymity_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper is properly anonymized.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you believe this paper discloses the author identity somehow (e.g. self-citations, links to non-anonymous repositories), please describe the violation to help the chairs consider the case.",
        "order": 8
    },
    "limitations": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Does the paper have a section entitled \"Limitations\"?",
        "order": 9
    },
    "limitations_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper has the 'Limitations' section.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If this paper is missing the required 'Limitations' section, please indicate if you noticed a description of limitations elsewhere.",
        "order": 10
    },
    "overall_level": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Does the submission seem to be a good-faith submission that merits full review?",
        "order": 11
    },
    "overall_level_justification": {
        "value": {
            "param": {
                "regex": ".{1,250}",
                "optional": False,
                "default": "N/A - this seems like a good-faith submission worthy of full review.",
                "type": "string"
            }
        },
        "description": "ARR is receiving many low-quality submissions -- some possibly generated -- that do not merit full review and put a strain on our volunteer reviewer resources. If you notice a submission that is clearly not in good faith, please indicate that the chairs should consider desk rejection, and provide your rationale.  Hallucinated citations are one of the possible indicators.",
        "order": 12
    },
    "responsible_checklist": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Have the authors completed the responsible NLP research checklist in good faith?",
        "order": 13
    },
    "potential_violation_justification": {
        "value": {
            "param": {
                "regex": ".{1,250}",
                "optional": False,
                "default": "N/A - the authors filled in the responsible NLP checklist in good faith.",
                "type": "string"
            }
        },
        "description": "If the authors provided incorrect, incomplete or misleading information in this checklist, please give a brief explanation of the issue. Bad-faith responses can be grounds for desk rejection. If the authors did provide a reasonable response, but you disagree with it scientifically, this should be considered in the review process.",
        "order": 14
    },
    "need_ethics_review": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Should this paper be sent for an in-depth ethics review? We have a small ethics committee that can specially review very challenging papers when it comes to ethical issues. If this seems to be such a paper, then please explain why below, and we will try to ensure that it receives a separate review. Please refer to https://aclrollingreview.org/ethics-flagging-guidelines/",
        "order": 15
    },
    "ethics_review_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper does not need an ethics review.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "Please provide a meaningful justification for why this paper needs an ethics review. Note that lack of ethical considerations section, limitations section, copyright details etc. should be directly communicated to the authors in your reviews, and often do not need a full ethics review. When in doubt, please flag. For more guidelines on ethics review flagging, see https://aclrollingreview.org/ethics-flagging-guidelines/",
        "order": 16
    },
    "number_of_assignments": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "This and the following questions aim to ensure that the submission is adequately handled, if it is accepted for review. \n\n Does the submission have 3 reviewers?",
        "order": 17
    },
    "diversity": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Are the reviewers diverse with respect to seniority, geographies and institutions? If not, answer 'no' and please modify the assignments",
        "order": 18
    },
    "resubmission": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "This paper is a not a resubmission"
                ],
                "optional": True,
                "type": "string"
            }
        },
        "description": "If the paper is a resubmission, does the link to the previous submission work?",
        "order": 19
    },
    "resubmission_reassignments": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "This paper is a not a resubmission"
                ],
                "optional": True,
                "type": "string"
            }
        },
        "description": "If this is a resubmission, has the authors' request regarding keeping or changing reviewers been respected? If not, answer 'No' and please modify the assignments",
        "order": 20
    },
    "resubmission_notes": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No",
                    "This paper is a not a resubmission"
                ],
                "optional": True,
                "type": "string"
            }
        },
        "description": "If this is a resubmission, is it accompanied by revision notes listing the changes made? (field: 'explanation of revisions PDF'). It should contain a good-faith attempt to incorporate reasonable feedback from the past cycle, or explain why it should be disregarded.",
        "order": 21
    },
    "other_issues": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "description": "Please let us know if you have any other serious concerns about this submission that should be considered by the chairs, e.g. possible salami slicing concerns (https://aclrollingreview.org/cfp#originality). Markdown formatting and latex formulas can be used.",
        "order": 22
    }
}



arr_reviewer_checklist = {
    "appropriateness": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Is the paper appropriate for *CL? ARR is NOT a general machine learning venue: submissions should make a clear contribution to computational processing of natural language.",
        "order": 1
    },
    "appropriateness_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper makes a contribution to computational processing of natural language.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you believe this paper is not relevant for *CL, please explain your reasoning to help the chairs consider the case.",
        "order": 2
    },
    "formatting": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Is the paper properly formatted according to the ACL guidelines? (https://acl-org.github.io/ACLPUB/formatting.html)",
        "order": 3
    },
    "formatting_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper is properly formatted.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you believe this paper is not appropriately formatted (e.g. some text is too small to be legible when printed on A4 paper), please describe the violation to help the chairs consider the case.",
        "order": 4
    },
    "length": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Does the paper have the proper length? Short papers: 4 content pages maximum; Long papers: 8 content pages maximum. Sections on ethical considerations and limitations do not count towards page limit.",
        "order": 5
    },
    "length_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper is within the page limits.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you believe this paper is violating the page limit rules (e.g. appendix contains materials critical to understanding the main paper), please describe the violation to help the chairs consider the case.",
        "order": 6
    },
    "anonymity": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Is the paper properly anonymized?",
        "order": 7
    },
    "anonymity_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper is properly anonymized.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you believe this paper discloses the author identity somehow (e.g. self-citations, links to non-anonymous repositories), please describe the violation to help the chairs consider the case.",
        "order": 8
    },
    "limitations": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Does the paper have a section entitled \"Limitations\"?",
        "order": 9
    },
    "limitations_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper has the 'Limitations' section.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "If this paper is missing the required 'Limitations' section, please indicate if you noticed a description of limitations elsewhere.",
        "order": 10
    },
    "overall_level": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Does the submission seem to be a good-faith submission that merits full review?",
        "order": 11
    },
    "overall_level_justification": {
        "value": {
            "param": {
                "regex": ".{1,250}",
                "optional": False,
                "default": "N/A - this seems like a good-faith submission worthy of full review.",
                "type": "string"
            }
        },
        "description": "ARR is receiving many low-quality submissions -- some possibly generated -- that do not merit full review and put a strain on our volunteer reviewer resources. If you notice a submission that is clearly not in good faith, please indicate that the chairs should consider desk rejection, and provide your rationale.  Hallucinated citations are one of the possible indicators.",
        "order": 12
    },
    "responsible_checklist": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Have the authors completed the responsible NLP research checklist in good faith?",
        "order": 13
    },
    "potential_violation_justification": {
        "value": {
            "param": {
                "regex": ".{1,250}",
                "optional": False,
                "default": "N/A - the authors filled in the responsible NLP checklist appropriately.",
                "type": "string"
            }
        },
        "description": "If the authors provided incorrect, incomplete or misleading information in this checklist, please give a brief explanation of the issue. Bad-faith responses can be grounds for desk rejection. If the authors did provide a reasonable response, but you disagree with it scientifically, this should be considered in the review process.",
        "order": 14
    },
    "need_ethics_review": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes",
                    "No"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Should this paper be sent for an in-depth ethics review? We have a small ethics committee that can specially review very challenging papers when it comes to ethical issues. If this seems to be such a paper, then please explain why below, and we will try to ensure that it receives a separate review. Please refer to https://aclrollingreview.org/ethics-flagging-guidelines/",
        "order": 15
    },
    "ethics_review_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "default": "N/A - this paper does not need an ethics review.",
                "optional": False,
                "type": "string"
            }
        },
        "description": "Please provide a meaningful justification for why this paper needs an ethics review. Note that lack of ethical considerations section, limitations section, copyright details etc. should be directly communicated to the authors in your reviews, and often do not need a full ethics review. When in doubt, please flag. For more guidelines on ethics review flagging, see https://aclrollingreview.org/ethics-flagging-guidelines/",
        "order": 16
    },
    "other_issues": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "type": "string"
            }
        },
        "description": "Please let us know if you have any other serious concerns about this submission that should be considered by the chairs, e.g. possible salami slicing concerns (https://aclrollingreview.org/cfp#originality). Markdown formatting and latex formulas can be used.",
        "order": 17
    }
}


arr_review_rating_content = {
    "I1_not_specific": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review is not specific enough."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: missing references are not specified.",
        "order": 1
    },
    "I2_reviewer_heuristics": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review exhibits one or more of the reviewer heuristics discussed in the ARR reviewer guidelines: https://aclrollingreview.org/reviewertutorial"
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Examples: 'not SOTA', 'not novel', 'not suprising', 'too simple'. Note that such criticisms *may* be legitimate, if the reviewer explains their reasoning and backs it up with arguments/evidence/references. This flag should only be used to report cases where the reviewer has not done due diligence.",
        "order": 2
    },
    "I3_score_mismatch": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review score(s) do not match the text of the review."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "'Overall assessment' score is a combination of several factors. Two of them are reflected in the 'soundness' and 'reproducibility' scores, which assess the technical merit of the submission. If they are low, this should be backed up by the text of the review. The 'excitement' score is subjective and may not be justified in text (e.g. different researchers have different ideas of what is exciting and presentation-worthy).",
        "order": 3
    },
    "I4_unprofessional_tone": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The tone of the review does not conform to professional conduct standards."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Examples: rude reviews, sexist/racist/ageist etc. insinuations.",
        "order": 4
    },
    "I5_expertise": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review does not evince expertise."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Examples: reviews that are not based on a deep understanding of the submission, or the core methodology used in this research area. This rubric can also be used for reviews suspected of being auto-generated.",
        "order": 5
    },
    "I6_type_mismatch": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review does not match the type of paper."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: a short paper expected to provide more experiments than is necessary to support the stated claim.",
        "order": 6
    },
    "I7_contribution_mismatch": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review does not match the type of contribution."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Examples: experimental results expected from a paper relying on a different methodology.",
        "order": 7
    },
    "I8_missing_review": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review is missing or is uninformative."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: one-liner reviews with generic criticisms.",
        "order": 8
    },
    "I9_late_review": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review was late."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: the review came too late to be addressed in the author response.",
        "order": 9
    },
    "I10_unreasonable_requests": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The reviewer requests experiments that are not needed to demonstrate the stated claim."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: requests for comparisons with the latest 'closed' models when it is not relevant for the research question.",
        "order": 10
    },
    "I11_non_response": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review does not acknowledge critical evidence in the author response."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "The reviewers are volunteers, and are not required to respond to all author comments. Many do not respond in the forum, but do edit their reviews after seeing the author response. You should only use this rubric when there is a critical misunderstanding or unnoticed evidence, which would significantly impact key claims made in the review.",
        "order": 11
    },
    "I12_revisions_unacknowledged": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The review does not acknowledge the revisions"
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "[For revised submissions only:] the review does not acknowledge the revisions documented in revision notes, without sufficient justification.",
        "order": 12
    },
    "I13_other": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "Some other technical violation of the peer review process."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Please explain your issue in sufficient detail below.",
        "order": 13
    },
    "justification": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": False,
                "input": "textarea",
                "markdown": True,
                "maxLength": 2000,
                "type": "string"
            }
        },
        "order": 14,
        "description": "Describe the issue(s) with this review, clearly and concisely, with supporting evidence. You can use markdown. Please start the description for each type of issue with a new paragraph that starts with the review issue code. For example: `I2. The reviewer states [...]. We believe that this corresponds to review issue type I2, because [...]`.\n\nIn case of reviewers not changing their scores based on the discussion, it is not in your interest to try to present a one-sided view of a reasonable scientific disagreement. Please include the link to the specific comment."
    }
}

arr_metareview_rating_content = {
    "MI1_not_specific": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The meta-review is not specific enough."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: the metareview requests revisions but is not specific enough about what should be changed.",
        "order": 1
    },
    "MI2_technical_problem": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The meta-review has a technical issue"
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: meta-review for the wrong paper was submitted by mistake.",
        "order": 2
    },
    "MI3_guidelines_violation": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The meta-review has a serious procedural violation of AC guidelines."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: the meta-review is not based on a deep understanding of the submission, or the core methodology used in this research area. This rubric can also be used for meta-reviews suspected of being auto-generated.",
        "order": 3
    },
    "MI4_unprofessional_tone": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The tone of the meta-review does not conform to professional conduct standards."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Examples: rude meta-reviews, sexist/racist/ageist etc. insinuations.",
        "order": 4
    },
    "MI5_author_response": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The meta-review does not acknowledge a key aspect of author response."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: the meta-review hinges on a key weakness that the authors provided a detailed response to (within the recommended discussion length), but neither reviewer or meta-reviewer said why the response was unsatisfactory.",
        "order": 5
    },
    "MI6_review_issue_ignored": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The meta-review fails to take into account a serious review issue."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Example: the authors reported a serious issue with the review(s), but the meta-reviewer ignored the report (note that this is different from disagreeing with the authors about that issue).",
        "order": 6
    },
    "MI7_score_mismatch": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The meta-review score does not match the text."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Examples: the score assigned with the metareview should be higher (or lower), given the revisions requested.",
        "order": 7
    },
    "MI8_revisions_unacknowledged": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "The meta-review does not acknowledge the revisions."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "[For revised submissions only:] the meta-review does not acknowledge the revisions documented in revision notes, without sufficient justification.",
        "order": 8
    },
    "MI9_other": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": [
                    "Some other technical violation of the meta review process."
                ],
                "optional": True,
                "deletable": True,
                "type": "string"
            }
        },
        "description": "Please explain your issue in sufficient detail below.",
        "order": 9
    },
    "metareview_rating_justification": {
        "value": {
            "param": {
                "minLength": 1,
                "optional": True,
                "input": "textarea",
                "markdown": True,
                "maxLength": 2000,
                "type": "string"
            }
        },
        "order": 10,
        "description": "Describe the issue(s) with this meta-review, clearly and concisely, with supporting evidence. You can use markdown. Please start the description for each type of issue with a new paragraph that starts with the review issue code. For example: `MI2. The meta-reviewer states [...]. We believe that this corresponds to review issue type MI2, because [...]`.\n\nThis form should only be used for reporting serious procedural issues with meta-reviews. It is not in your interest to try to present the senior area chairs with a one-sided view of a reasonable scientific disagreement."
    }
}

arr_submitted_contributor_forum = {
    'title': 'Submitted Service Contributor Form',
    'instructions': 'This form is required for all designated service contributors. If a designated contributor fails to complete it within 48h of the submission deadline in a given cycle, the submission(s) for which they are nominated will go into the lottery, and their reviewing will be subject to available capacity.'
}

arr_submitted_contributor_content = {
    "confirm_you_are_willing_to_serve_as_a_reviewer_or_AC": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "I will serve as a reviewer or area chair (AC) in this cycle if ARR considers me qualified.",
                    "I will serve as a reviewer or area chair (AC) in this cycle if ARR considers me qualified, but I would prefer to serve as an AC.",
                    "I will serve as a reviewer in this cycle if ARR considers me qualified, but I do not wish to be an AC.",
                    "I am already serving in this ARR cycle as one of: senior area chair, ethics reviewer, ethics chair, editor in chief, technical team, support team, or editorial staff, which I will specify in the next question."                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Per ACL [sustainable reviewing policy](https://aclrollingreview.org/sustainable-reviewing-2026) in effect from October 2026, submissions to ARR are guaranteed reviewing only if they contribute sufficient service capacity (as reviewer, chair or in other senior roles). No one individual may be designated as the service contributor for more than 2 submissions. The previous exception policy no longer applies: it is the responsibility of the submitting authors to ensure that the designated contributor is available and willing to serve in a given cycle. \n\n We clarify that the service expectations for the service contributors designated in cycle submissions are different from the regular volunteer service. If you are a designated service contributor in this cycle, your answers in this form override any previously indicated unavailability or service load preferences as an ARR volunteer reviewer or chair for this cycle.",
        "order": 1
    },
    "other_service_role": {
        "order": 2,
        "description": "If you selected “I am already serving” above, select all your current ARR roles. Otherwise, leave this blank. We will check these against ARR’s records.",
        "value": {
            "param": {
                "type": "string[]",
                "enum": [
                    "senior area chair",
                    "ethics reviewer or chair",
                    "ARR team",
                    "program chair",
                ],
                "input": "checkbox",
                "optional": True,
                "deletable": True,
                "fieldName": "Your service role(s) (if applicable)",
            }
        },
    },
    "confirm_emergency_policy": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "I confirm that in case of unforeseen circumstances I will provide a replacement."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Should the unforeseen circumstances prevent a designated contributor from completing their tasks on time, it is their responsibility to notify the chairs of the [when the tasks will be completed](https://aclrollingreview.org/reviewerguidelines#delay). If the tasks cannot be completed at all, designated contributors must file an [emergency declaration form](https://aclrollingreview.org/reviewerguidelines#emergency), where they must provide a qualified and willing replacement. Otherwise any submissions for which they serve, or which they co-author, will be desk rejected.",
        "order": 3
    },
    "confirm_endorsement": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "I confirm that the submission(s) for which I serve meet the expected quality level: ready for consideration for acceptance at a top-tier conference."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "To mitigate the problem of low-effort submissions, ARR adopts arXiv-style endorsement system. The designated service contributors must confirm that the submission(s), for which they serve, are at the quality level expected at a top-tier NLP conference. Cases of system abuse, including systematic endorsement of low-quality submissions, will be subject to sanctions of the ACL publication ethics committee. See the [sustainable reviewing policy](https://aclrollingreview.org/sustainable-reviewing-2026) for details.",
        "order": 4
    },
    "serving_as_a_regular_or_emergency_reviewer_or_AC": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I am willing to serve as an emergency reviewer or AC.",
                    "No, I am not willing to serve as an emergency reviewer or AC."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Some reviewers and ACs will be needed to quickly review (in 1-2 days) papers that are missing reviews at the end of the review period. Please indicate if you are willing to serve in this way.",
        "order": 5
    },
    "indicate_emergency_reviewer_load": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "N/A, in the previous question I indicated I do not wish to be an emergency reviewer or AC.",
                    "1",
                    "2",
                    "3"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "Please indicate how many papers you would be willing to do emergency reviews for if asked.",
        "order": 6
    },
    "are_you_a_student": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I am a Bachelors student, or an earlier education stage.",
                    "Yes, I am a Masters student.",
                    "Yes, I am a Doctoral student.",
                    "No, I am not a student."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "We collect this information because sometimes it is unclear from OpenReview profiles.",
        "order": 7
    },
    "what_is_your_highest_level_of_completed_education": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Bachelors or earlier",
                    "Masters",
                    "Doctorate"
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "We collect this information because sometimes it is unclear from OpenReview profiles.",
        "order": 8
    },
    "confirm_you_are_qualified_to_review": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I meet the ARR requirements to be a reviewer.",
                    "No, I do not meet the ARR requirements to be a reviewer."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "The ARR requirements for reviewers depend on both publications and career stage. Please see this page for the up-to-date list of criteria and qualifying venues, and assess whether you qualify: https://aclrollingreview.org/qualifications \n\n Note, we will check that your response matches online records. Having your self-reported status helps us identify issues with available data.",
        "order": 9
    },
    "confirm_your_profile_has_past_domains": {
        "description": "I confirm that I have specified in my OpenReview profile the full history of domains I am now and previously was affiliated with.",
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "Yes"
                ],
                "input": "checkbox",
                "optional": False
            }
        },
        "order": 10
    },
    "confirm_your_profile_has_all_email_addresses": {
        "description": "I confirm that I have specified in my OpenReview profile all (professional) email addresses I now use and have used before.",
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "Yes"
                ],
                "input": "checkbox",
                "optional": False
            }
        },
        "order": 11
    },
    "meta_data_donation": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, If selected as a reviewer, I consent to donating anonymous metadata of my review for research.",
                    "No, I do not consent to donating anonymous metadata of my review for research."
                ],
                "type": "string"
            }
        },
        "description": "If selected as reviewer, do you agree for the anonymized metadata associated with your reviews produced in this cycle to be included in a publicly available dataset? This dataset WILL include scores, anonymized paper and reviewer IDs that allow grouping the reviews by paper and by reviewer, as well as meta-review decisions and other numerical and categorical metadata. This dataset WILL NOT include any textual or uniquely attributable data like names, submission titles and texts, review texts, author responses, etc.",
        "order": 12
    },
    "indicate_your_research_areas": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": arr_tracks,
                "optional": False,
                "type": "string[]"
            }
        },
        "description": "If you are selected as a reviewer, we will need to know the research areas / tracks you are qualified to review for. Please select the most relevant research areas / tracks for your expertise. Note: we will try to find optimal matches, given the available information, but we cannot guarantee that everyone's preferences would be satisfied. You will be able to provide feedback on paper-reviewer matching in the review form.",
        "order": 13
    },
    "contribution_types": {
        "value": {
            "param": {
                "input": "checkbox",
                "enum": contribution_types,
                "optional": False,
                "type": "string[]"
            }
        },
        "description": "Please indicate what types of contributions you are overall interested in reviewing.",
        "order": 14
    },
    "indicate_your_languages": {
        "value": {
            "param": {
                "optional": True,
                "type": "string[]",
                "input": "select",
                "enum": iso_639_1_languages
            }
        },
        "description": "If you have expertise in any natural languages, select them here. This form supports languages in the ISO 639-1 standard.",
        "order": 15
    },
    "other_languages": {
        "value": {
            "param": {
                "optional": True,
                "type": "string"
            }
        },
        "description": "If a language you have expertise in is not listed above, list it here.",
        "order": 16
    },
    "confirm_your_openreview_profile_contains_a_DBLP_link": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "My OpenReview profile contains a link to my DBLP profile with just my papers.",
                    "My OpenReview profile contains a link to my DBLP profile, but it also includes other peoples' publications.",
                    "My DBLP profile cannot be added, because it is mixed with other peoples' publications and was already claimed in another OpenReview profile",
                    "N/A: I have no publications listed in DBLP."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you have DBLP listed publications, your OpenReview profile must contain a link to your profile. Since DBLP records are constructed automatically, we also ask you to check and specify whether this profile contains only your own papers.",
        "order": 17
    },
    "confirm_your_openreview_profile_contains_an_ACL_anthology_URL": {
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "My OpenReview profile contains a link to an ACL Anthology profile with just my papers.",
                    "My OpenReview profile contains a link to an ACL Anthology profile, but it also contains other peoples' publications.",
                    "My ACL Anthology profile cannot be added, because it is mixed with other peoples' publications and was already claimed in another OpenReview profile",
                    "N/A: I have no publications in ACL Anthology."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "description": "If you have publications listed on ACL Anthology, your OpenReview profile must contain a link to your profile. Since ACL Anthology records are constructed automatically, we also ask you to check and specify whether this profile contains only your own papers.",
        "order": 18
    },
    "confirm_your_openreview_profile_contains_your_ORCID_ID": {
        "description": "If you have any publicly available publications (including preprints), your OpenReview profile must contain a valid ORCID ID. If you maintain a correct record of your publications at ORCID, you may also indicate that (currently only used to study what resources are used in the community).",
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "My OpenReview profile contains a valid ORCID ID.",
                    "My OpenReview profile contains a valid ORCID ID and I maintain a correct record of my publications there.",
                    "N/A: I do not have any publications or preprints."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "order": 19,
    },
    "confirm_your_openreview_profile_contains_your_publication_record": {
        "description": "If you have have any publications (including preprints), please indicate whether you maintain a collection of your work in the Openreview profile. This is optional if your DBLP or Anthology profile is accurate. Otherwise, you must ensure that the list in your OpenReview profile is up-to-date and representative of your expertise. You can import your publications from DBLP and remove those that aren't yours.",
        "value": {
            "param": {
                "input": "radio",
                "enum": [
                    "Yes, I maintain a full list of my publications in my OpenReview profile.",
                    "Yes, I maintain a curated list of my publications in my OpenReview profile that is more representative of my expertise.",
                    "No, the publication list in my OpenReview profile is empty or noisy.",
                    "N/A: I do not have any publications or preprints."
                ],
                "optional": False,
                "type": "string"
            }
        },
        "order": 20,
    },
    "attribution": {
        "description": (
            "Please read and decide whether to transfer the license to your reviewing data for this iteration of ARR if you are selected as a reviewer.\n\n"
            "***DISCLAIMER***\n\n"
            "Your participation is strictly voluntary. By transferring this license you grant ACL the right to distribute the text of your review. In particular, we may include your review text, and scores, the revision history of a review, and author-flagged review issues in research datasets without revealing the OpenReview identifier that produced the review. Keep in mind that as with any text, your identity might be approximated using author profiling techniques with potential implications for your personal reputation. Only reviews and meta-reviews for accepted papers or donated papers after a two year grace period will be eventually made publicly available. The authors of the papers will have to agree to the release of the textual review data associated with their papers.\n\n"
            "Name of the ACL Conference: previous ARR cycle\n\n"
            "**Introduction**\n"
            "This Peer Reviewer Content License Agreement (\u201cAgreement\u201d) is entered into between the Association for Computational Linguistics (\u201cACL\u201d) and the Peer Reviewer listed above in connection with content developed and contributed by Peer Reviewer during the peer review process (referred as \u201cPeer Review Content\u201d). In exchange of adequate consideration, ACL and the Peer Reviewer agree as follows:\n\n"
            "**Section 1: Grant of License**\n"
            "Peer Reviewer grants ACL a worldwide, irrevocable, and royalty-free license to use the Peer Review Content developed and prepared by Peer Reviewer in connection with the peer review process for the ACL Conference listed above, including but not limited to text, review form scores and metadata, charts, graphics, spreadsheets, the before- and after-rebuttal versions of the review text and scores, author-flagged review issues and any other materials according to the following terms:\n"
            "A. For Peer Review Content associated with papers accepted for publication or upon the passing of two years from the date of submission, whichever event occurs first, and subject to the Authors permission, ACL may reproduce, publish, distribute, prepare derivative work, and otherwise make use of the Peer Review Content, and to sub-license the Peer Review Content to the public according to terms of the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.\n"
            "B. For Peer Review Content associated with papers not permitted for publication by the Authors, ACL may use the Peer Review Content for internal research, program analysis, and record- keeping purposes. Notwithstanding the foregoing, the Parties acknowledge and agree that this Agreement does not transfer to ACL the ownership of any proprietary rights pertaining to the Peer Review Content, and that Peer Review retains respective ownership in and to the Peer Review Content.\n\n"
            "**Section 2: Attribution and Public Access License**\n"
            "A.The Parties agree that for purpose of administering the public access license, ACL will be identified as the licensor of the Content with the following copyright notice: Copyright \u00a9 2026 administered by the Association for Computational Linguistics (ACL) on behalf of ACL content contributors: ______________ (list names of peer reviewers who wish to be attributed), and other contributors who wish to remain anonymous. Content displayed on this webpage is made available under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License. B.In the event Peer Reviewer intends to modify the attribution displayed in connection with the copyright notice above, ACL will use reasonable efforts to modify the copyright notice after receipt of Peer Reviewer\u2019s written request. Notwithstanding the foregoing, Peer Reviewer acknowledges and agrees that any modification in connection with attribution will not be retroactively applied. C.The Parties understand and acknowledge that the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License is irrevocable once granted unless the licensee breaches the public access license terms.\n\n"
            "**Section 3: Warranty**\n"
            "Peer Reviewer represents and warrants that the Content is Peer Reviewer\u2019s original work and does not infringe on the proprietary rights of others. Peer Reviewer further warrants that he or she has obtained all necessary permissions from any persons or organizations whose materials are included in the Content, and that the Content includes appropriate citations that give credit to the original sources.\n\n"
            "**Section 4: Legal Relationship**\n"
            "The Parties agree that this Agreement is not intended to create any joint venture, partnership, or agency relationship of any kind; and both agree not to contract any obligations in the name of the other.\n\n"
            "Unless the peer reviewer elects to be attributed according to Section 2, the peer reviewer\u2019s name will not be identified in connection with publication of the Peer Review Content. If you wish to be attributed, please check the box below. ATTENTION: this will allow you to get credit for your reviews, but it will also DEANONYMIZE your reviews. Please select after careful consideration."
        ),
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "Yes, I wish to be attributed.",
                    "No, I do not wish to be attributed."
                ],
                "input": "radio",
                "optional": True
            }
        },
        "order": 21
    },
    "agreement": {
        "description": "By selecting 'I agree' below you confirm that you agree to this license agreement if you are selected to review. If you select 'I agree for this cycle and all future cycles until I explicitly revoke my decision', your decision to donate your data will carry over to the next cycle of ARR and your reviewing data will be donated by default. If you change your mind in the future, you have to submit a response to this task in the future cycle to enable the default opt-out behavior again.",
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "I agree",
                    "I agree for this cycle and all future cycles until I explicitly revoke my decision",
                    "I do not agree"
                ],
                "input": "radio",
                "optional": False
            }
        },
        "order": 23
    }
}

arr_withdrawal_content = {
    "comment": {
        "order": 4,
        "description": "Any comments? (optional)",
        "value": {
            "param": {
                "type": "string",
                "maxLength": 200000,
                "input": "textarea",
                "optional": True,
                "deletable": True,
                "markdown": True
            }
        }
    },
    "policy_confirmation": {
        "description": "I confirm that I actually need to withdraw the paper (e.g. because I plan to resubmit to another venue before the end of this cycle).\n\n In many cases authors request a withdrawal AFTER the release of meta-reviews. This is NOT needed, because the paper is NO LONGER UNDER REVIEW and can be resubmitted anywhere without withdrawal from ARR.",
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "I confirm that I need to withdraw my submission, for which I have not yet received a meta-review."
                ],
                "input": "radio",
                "optional": False
            }
        },
        "order": 2
    },
    "withdrawal_confirmation": {
        "description": "I am aware of and accept the implications of withdrawing this submission from ARR. In particular, the submission will not be fully reviewed and ready for commitment in this cycle, and any earlier reviewed versions will also be ineligible for commitment. I will also *not* be able to resubmit it to ARR without restoring this submission. If I have received even one review for it -- withdrawal will *not* make it disappear. Any further revisions would still count as resubmissions, and they must be accompanied with an explanation of revisions. See https://aclrollingreview.org/cfp#withdrawal.",
        "value": {
            "param": {
                "type": "string",
                "enum": [
                    "I have read and agree with the venue's withdrawal policy on behalf of myself and my co-authors."
                ],
                "input": "radio",
                "optional": False
            }
        },
        "order": 3
    }
}

arr_delay_notification_content = {
    "notification": {
        "order": 1,
        "description": "Please specify the exact date and time (with timezone) when your review will be submitted. You may also optionally provide a brief explanation. Note that if your paper was assigned more than 1 week before reviews are due, the delayed review or meta-review will make you ineligible for 'great reviewer/chair' recognition and a chance to get free conference registration: https://aclrollingreview.org/incentives2025",
        "value": {
            "param": {
                "type": "string",
                "maxLength": 2000,
                "markdown": False,
                "input": "textarea",
                "optional": False
            }
        }
    }
}

arr_emergency_declaration_content = {
    "declaration": {
        "order": 1,
        "description": "I certify that I have a personal emergency of the following kind that will make it impossible for me to complete my (meta)-review for this submission.",
        "value": {
            "param": {
                "type": "string",
                "input": "radio",
                "enum": [
                    "Medical",
                    "Family",
                    "Other"
                ]
            }
        }
    },
    "explanation": {
    "order": 2,
    "description": "[OPTIONAL] Any additional comments for the chairs.",
        "value": {
            "param": {
                "type": "string",
                "maxLength": 200000,
                "markdown": True,
                "input": "textarea",
                "optional": True,
                "deletable": True
            }
        }
    },        
    "emergency_replacement": {
        "order": 3,
        "description": "[MANDATORY FOR DESIGNATED SERVICE CONTRIBUTORS] If you are providing service in support of a submission under review in this cycle, please provide a substitute, willing and qualified (see https://aclrollingreview.org/qualifications) to perform your tasks in this research area. \n\n Under the new sustainable reviewing policy (https://aclrollingreview.org/sustainable-reviewing-2026), emergency replacement search will be performed by chairs only for volunteer contributors. In other cases, failure to provide substitute contributors will result in **desk rejection of any submissions co-authored or supported by the missing service contributor**.\n\n Note: you need to file the emergency declaration form for every submission where you are unable to complete your task (they are not automatically visible to chairs across submission forums). You may indicate different replacements in different submissions.",
        "value": {
            "param": {
                "type": "profile{}",
                "regex": "^~\\S+$|([a-z0-9_\\-\\.]{1,}@[a-z0-9_\\-\\.]{2,}\\.[a-z]{2,},){0,}([a-z0-9_\\-\\.]{1,}@[a-z0-9_\\-\\.]{2,}\\.[a-z]{2,})",
                "optional": True
            }
        }
    },
    "contingency_planning": {
        "order": 4,
        "description": "[MANDATORY FOR DESIGNATED SERVICE CONTRIBUTORS] If you are providing a substitute, please confirm that they have agreed to serve, and are aware of the following protocol. They should monitor their inbox for assignment notification. The reassignment will be performed automatically where possible, and then the new contributor should have access to the submission at once. In COI cases the replacement contributor will be added to the emergency pool and assigned manually (possibly to another submission). In case of any delays (within a few days past the deadline), they should file a [delay notification](https://aclrollingreview.org/reviewerguidelines#delay) indicating when the task will be completed.",
            "value": {
                "param": {
                    "type": "string",
                    "enum": [
                        "I confirm that the substitute service contributor has agreed to serve in my place, and will file a delay notification if necessary."
                    ],
                    "input": "radio",
                    "optional": True,
                    "order": 4
                }
            }
        }        
}

arr_great_or_irresponsible_reviewer_content = {
    "rating": {
        "order": 1,
        "description": "This button allows to indicate which reviewers did a great job or were highly irresponsible. See this post on the new peer review incentives at ACL venues:  https://aclrollingreview.org/incentives2025 \n\n Great review: the reviewer went above expectations, e.g. in a highly rigorous review, in investing the effort to champion the paper, in thoughtful engagement with authors, in an active discussion with other reviewers, in patient and constructive feedback, in heroic emergency reviews performed quickly and with high quality. \n\n Completely unacceptable review: the review is so deeply problematic that it makes you question this reviewer's future roles in ARR. This rubric should be used not for the more common cases of guidelines violations, but in extreme cases (e.g. clear violations of policy on AI assistance, extremely terse or rude reviews). This recommendation may be informed by the review issue reports from the authors, or something you noticed yourself. Note that the authors tend to only flag negative reviews, but positive reviews may also be problematic, e.g. when the paper is clearly deeply flawed but the reviewer recommends acceptance.",
        "value": {
            "param": {
                "type": "string",
                "input": "radio",
                "enum": [
                    "0: This review merits a 'great reviewer' award",
                    "1: This review is unacceptable in quality"
                ]
            }
        }
    },
    "justification": {
        "order": 2,
        "description": "Please add a short justification for your recommendation (1-3 sentences)",
        "value": {
            "param": {
                "type": "string",
                "maxLength": 1000,
                "markdown": True,
                "input": "textarea",
                "optional": True
            }
        }
    }
}

arr_great_or_irresponsible_ac_content = {
    "rating": {
        "order": 1,
        "description": "This button allows to indicate which ACs did a great job or were highly irresponsible. See this post on the new peer review incentives at ACL venues:  https://aclrollingreview.org/incentives2025 \n\n Great meta-review: the AC went above expectations, e.g. in a highly rigorous meta-review, in extra effort to engage the reviewers or verify the claims of the submission, in ensuring that the process timeline was observed despite high volume of emergency reassignments. \n\n Completely unacceptable meta-review: the meta-review is so deeply problematic that it makes you question this AC's future roles in ARR. This rubric should be used not for the more common cases of guidelines violations, but in extreme cases (e.g. clear violations of policy on AI assistance, extremely terse or rude meta-reviews). This recommendation may be informed by the meta-review issue reports from the authors, or something you noticed yourself. Note that the authors tend to only flag negative meta-reviews, but positive reviews may also be problematic, e.g. when the paper is clearly deeply flawed but the AC recommends acceptance.",
        "value": {
            "param": {
                "type": "string",
                "input": "radio",
                "enum": [
                    "0: This meta-review merits a 'great area chair' award",
                    "1: This meta-review is unacceptable in quality"
                ]
            }
        }
    },
    "justification": {
        "order": 2,
        "description": "Please add a short justification for your recommendation (1-3 sentences)",
        "value": {
            "param": {
                "type": "string",
                "maxLength": 1000,
                "markdown": True,
                "input": "textarea",
                "optional": True
            }
        }
    }
}
