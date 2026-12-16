# Tests

```sh
pip install -r requirements.txt
python3 -m pytest tests
```

All data in the tests is fictional. Eight tests need the original source documents and are skipped without them: two shell-reader tests when `TRACEABILITY_SOURCES` is unset, and six upload replays, one for each development and held-out family, when `TFL_UPLOAD_SOURCES` is unset. Other tests skip when Ghostscript, Node, pypdf, defusedxml, tesserocr, or its language data is missing. Run `python3 -m pytest tests -rs` to list every skip and its reason. `tests/browser/` holds separate browser checks of the reviewer page and the demo page. No test may reach an outside host: `conftest.py` removes `ANTHROPIC_API_KEY` and refuses any connection that is not to loopback, so a test that would call a model fails.

## Review findings and the tests that would catch them again

| Finding | Test |
| --- | --- |
| Scoring credited a link whose passage was missing, using the proposed quotation as its own source text | `test_score_mappings.py::test_unverified_links_never_earn_credit`, `::test_reviewer_found_passage_counts_only_with_its_saved_text` |
| A run file's or sidecar's passage text was trusted | `test_evaluation.py::test_run_file_text_is_not_trusted_when_the_sap_is_supplied`, `test_review_findings.py::test_forged_reviewer_passage_earns_nothing_when_the_sap_is_supplied` |
| A held-out report with one system, a missing family, or unchecked settings could pass | `test_evaluation.py::test_held_out_gates_run_before_any_reference_is_read`, `::test_run_settings_must_equal_the_frozen_configuration`, `::test_fallback_model_partial_run_and_mixed_settings_are_refused` |
| The frozen file could be edited after the tag | `test_evaluation.py::test_freeze_requires_a_clean_tree_then_detects_later_changes` |
| Gate scripts, scorers, reference answers, and dependencies were outside the fingerprint | `test_evaluation.py::test_freeze_requires_a_clean_tree_then_detects_later_changes` |
| A failed held-out run could be repeated and its error named held-out components | `test_evaluation.py::test_failure_after_references_open_spends_the_run_and_names_no_component` |
| An unwritable output path consumed the single run | `test_evaluation.py::test_held_out_gates_run_before_any_reference_is_read` |
| Held-out reference quotations could be exported for adjudication at any time | `test_review_findings.py::test_held_out_adjudication_waits_for_the_completed_final_evaluation` |
| Reviewer search passages were lost on restart | `test_review.py::test_reviewer_found_passage_is_saved_and_reloaded_for_audit`, `test_reviewer_end_to_end.py::test_correct_restart_export_and_score`, `test_review_findings.py::test_missing_passages_file_is_reported_instead_of_exporting_an_unauditable_citation` |
| The searched SAP could differ from the run's SAP version | `test_review_findings.py::test_run_made_against_another_sap_version_cannot_be_searched` |
| The export mixed rejected proposals with final evidence | `test_review.py::test_rejected_and_pending_proposals_never_appear_as_final_evidence` |
| A blinded reviewer could read proposals through the export | `test_review_findings.py::test_export_from_the_page_hides_proposals_the_reviewer_was_not_shown` |
| Hybrid retrieval truncated mismatched embedding dimensions and accepted invalid values | `test_hybrid_and_shells.py::test_mismatched_embedding_dimensions_are_refused`, `test_review_findings.py::test_missing_or_infinite_embedding_values_are_refused` |
| The frozen commit differed from the run's commit and blocked the final evaluation | `test_evaluation.py::test_freeze_commit_tag_run_evaluate_sequence` |
| Baseline quotations crossing a paragraph break were scored as unsupported with no human check | `test_review_findings.py::test_baseline_quotation_crossing_a_paragraph_break_is_scored_like_any_verified_link` |
| Unsigned annotations could reach the held-out run | `test_evaluation.py::test_unsigned_held_out_annotations_block_the_run` |

## Findings of the outside review of December 16, 2026, in the experiments and the reviewer tools

| Finding | Test |
| --- | --- |
| A flag-only audit with a second look added passages to the answer it was meant to leave alone | `test_audit.py::test_with_flag_only_a_second_look_leaves_the_answer_alone_and_keeps_its_passages_as_a_suggestion` |
| Auditing an audited file again dropped the record of a second look | `test_audit.py::test_an_entry_that_already_had_a_second_look_is_returned_as_it_is_with_no_call` |
| A passage number that named no cited passage was read as missing evidence | `test_audit.py::test_a_passage_number_that_names_no_cited_passage_makes_the_audit_unusable` |
| An objection with no detail specified is lowered to partially supported. The rule is kept and the case is marked | `test_audit.py::test_an_objection_with_no_detail_specified_still_lowers_to_partially_supported_and_is_marked` |
| Example selection replaced the supported example it had just put in | `test_exemplars.py::test_when_the_most_alike_examples_have_neither_side_both_are_put_in_and_neither_replaces_the_other` |
| A ledger quotation that failed the check was carried as evidence, and a finding lowered by it looked like a missing detail | `test_ledger.py::test_a_quotation_that_failed_the_check_is_kept_out_of_the_evidence_and_listed_in_the_record`, `::test_a_finding_lowered_only_because_a_quotation_failed_is_marked` |
| The ledger cannot catch a detail the model leaves out. This is a known limit | `test_ledger.py::test_a_detail_the_ledger_leaves_out_is_not_caught` |
| A second save on one component counted the time before the first save again | `test_reviewer_app.py::test_the_page_starts_the_clock_again_after_a_save` |
| A save with no duration was averaged in as zero seconds, and a pending component was timed | `test_reviewer_study_tools.py::test_a_pending_component_is_not_timed_and_a_save_without_a_duration_adds_no_time`, `::test_a_duration_that_is_not_a_finite_number_is_not_counted` |
| A save with no condition was reported as reviewed with proposals | `test_reviewer_study_tools.py::test_a_save_without_a_condition_is_reported_as_not_recorded` |
| A plan whose order named a component with no condition showed its proposal | `test_reviewer_app.py::test_a_plan_whose_order_and_assignments_differ_is_refused` |
| The crossover draw included a constructed shell | `test_reviewer_study_tools.py::test_the_crossover_draw_leaves_out_constructed_shells`, `::test_the_command_records_how_many_constructed_components_it_left_out` |
| Two run entries with one mapping ID were collapsed into one | `test_review.py::test_two_entries_with_one_mapping_id_are_refused` |
