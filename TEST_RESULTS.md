# Test results

Linux, Python 3.13.18. Model calls are faked.

```
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0 -- /tmp/v/bin/python
rootdir: /tmp/v2
plugins: anyio-4.17.0, cov-7.1.0
collecting ... collected 91 items

tests/test_app.py::test_chat_is_logged_with_server_side_identity PASSED  [  1%]
tests/test_app.py::test_backup_model_is_used_when_main_times_out PASSED  [  2%]
tests/test_app.py::test_both_models_failing_is_logged_as_failure PASSED  [  3%]
tests/test_app.py::test_old_database_is_upgraded PASSED                  [  4%]
tests/test_app.py::test_database_failure_does_not_lose_the_answer PASSED [  5%]
tests/test_app.py::test_dashboard_page_and_data PASSED                   [  6%]
tests/test_app.py::test_mock_mode_without_provider_key PASSED            [  7%]
tests/test_audit2.py::test_fallback_settings_invalidate_cache[LLM_TIMEOUT-1.0] PASSED [  8%]
tests/test_audit2.py::test_fallback_settings_invalidate_cache[LLM_RETRIES-3] PASSED [  9%]
tests/test_audit2.py::test_fallback_settings_invalidate_cache[REQUEST_DEADLINE-2.0] PASSED [ 10%]
tests/test_audit2.py::test_invalid_keys_are_limited_and_headers_do_not_help PASSED [ 12%]
tests/test_audit2.py::test_flood_does_not_lock_out_or_use_the_quota_of_valid_clients PASSED [ 13%]
tests/test_audit2.py::test_invalid_key_is_refused_before_the_body_is_parsed PASSED [ 14%]
tests/test_audit2.py::test_global_failure_limit_bounds_memory_and_expires PASSED [ 15%]
tests/test_audit2.py::test_attempts_include_retries_and_backup PASSED    [ 16%]
tests/test_audit2.py::test_failed_requests_record_their_attempts PASSED  [ 17%]
tests/test_audit2.py::test_provider_time_and_request_time_are_separate PASSED [ 18%]
tests/test_audit2.py::test_migration_keeps_history PASSED                [ 19%]
tests/test_auth_and_limits.py::test_bad_keys_are_refused_without_calling_the_model[] PASSED [ 20%]
tests/test_auth_and_limits.py::test_bad_keys_are_refused_without_calling_the_model[wrong-key-wrong-key-00] PASSED [ 21%]
tests/test_auth_and_limits.py::test_bad_keys_are_refused_without_calling_the_model[test-key-for-alice-00000] PASSED [ 23%]
tests/test_auth_and_limits.py::test_bad_keys_are_refused_without_calling_the_model[test-key-for-alice-000000x] PASSED [ 24%]
tests/test_auth_and_limits.py::test_missing_header_and_password_are_not_api_credentials PASSED [ 25%]
tests/test_auth_and_limits.py::test_no_configured_clients_means_closed PASSED [ 26%]
tests/test_auth_and_limits.py::test_changing_headers_does_not_bypass_the_limit PASSED [ 27%]
tests/test_auth_and_limits.py::test_global_limit PASSED                  [ 28%]
tests/test_auth_and_limits.py::test_window_expires_and_zero_limit_blocks PASSED [ 29%]
tests/test_auth_and_limits.py::test_keys_never_appear_in_responses_logs_or_database PASSED [ 30%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[alice] PASSED [ 31%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[alice:short] PASSED [ 32%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[:kkkkkkkkkkkkkkkkkkkk] PASSED [ 34%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[a:test-key-for-alice-000000,a:test-key-for-bob-11111111] PASSED [ 35%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[a:test-key-for-alice-000000,b:test-key-for-alice-000000] PASSED [ 36%]
tests/test_auth_and_limits.py::test_password_checks PASSED               [ 37%]
tests/test_auth_and_limits.py::test_public_server_without_password_is_closed PASSED [ 38%]
tests/test_cache.py::test_whitespace_differences_are_different_questions[if x:\n    a()\nb()-if x:\n    a()\n    b()] PASSED [ 39%]
tests/test_cache.py::test_whitespace_differences_are_different_questions[a b-a\nb] PASSED [ 40%]
tests/test_cache.py::test_whitespace_differences_are_different_questions[a b-a  b] PASSED [ 41%]
tests/test_cache.py::test_whitespace_differences_are_different_questions[hi-hi ] PASSED [ 42%]
tests/test_cache.py::test_configuration_change_invalidates_cache[LLM_BASE_URL-http://other.test/v1/] PASSED [ 43%]
tests/test_cache.py::test_configuration_change_invalidates_cache[LLM_MODEL-main-2] PASSED [ 45%]
tests/test_cache.py::test_configuration_change_invalidates_cache[LLM_BACKUP_MODEL-backup-2] PASSED [ 46%]
tests/test_cache.py::test_configuration_change_invalidates_cache[LLM_REASONING_EFFORT-high] PASSED [ 47%]
tests/test_cache.py::test_configuration_change_invalidates_cache[SYSTEM_PROMPT-new prompt] PASSED [ 48%]
tests/test_cache.py::test_one_client_never_gets_anothers_cached_answer PASSED [ 49%]
tests/test_cache.py::test_fields_cannot_spill_into_each_other PASSED     [ 50%]
tests/test_cache.py::test_expired_entries_are_ignored_and_deleted PASSED [ 51%]
tests/test_concurrency.py::test_identical_requests_share_one_model_call PASSED [ 52%]
tests/test_concurrency.py::test_different_clients_or_messages_are_not_shared PASSED [ 53%]
tests/test_concurrency.py::test_shared_failure_reaches_everyone_and_is_not_remembered PASSED [ 54%]
tests/test_concurrency.py::test_one_caller_leaving_does_not_cancel_the_others PASSED [ 56%]
tests/test_evals.py::test_scoring PASSED                                 [ 57%]
tests/test_evals.py::test_bad_change_is_blocked PASSED                   [ 58%]
tests/test_evals.py::test_unfinished_runs_are_not_scored PASSED          [ 59%]
tests/test_llm.py::test_invalid_response_goes_to_backup[not json] PASSED [ 60%]
tests/test_llm.py::test_invalid_response_goes_to_backup[no choices] PASSED [ 61%]
tests/test_llm.py::test_invalid_response_goes_to_backup[empty choices] PASSED [ 62%]
tests/test_llm.py::test_invalid_response_goes_to_backup[wrong type] PASSED [ 63%]
tests/test_llm.py::test_invalid_response_goes_to_backup[missing content] PASSED [ 64%]
tests/test_llm.py::test_invalid_response_goes_to_backup[null content] PASSED [ 65%]
tests/test_llm.py::test_invalid_response_goes_to_backup[empty content] PASSED [ 67%]
tests/test_llm.py::test_invalid_response_goes_to_backup[blank content] PASSED [ 68%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[not json] PASSED [ 69%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[no choices] PASSED [ 70%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[empty choices] PASSED [ 71%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[wrong type] PASSED [ 72%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[missing content] PASSED [ 73%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[null content] PASSED [ 74%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[empty content] PASSED [ 75%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[blank content] PASSED [ 76%]
tests/test_llm.py::test_retry_rules[429-expected0] PASSED                [ 78%]
tests/test_llm.py::test_retry_rules[500-expected1] PASSED                [ 79%]
tests/test_llm.py::test_retry_rules[502-expected2] PASSED                [ 80%]
tests/test_llm.py::test_retry_rules[503-expected3] PASSED                [ 81%]
tests/test_llm.py::test_retry_rules[504-expected4] PASSED                [ 82%]
tests/test_llm.py::test_retry_rules[failure5-expected5] PASSED           [ 83%]
tests/test_llm.py::test_retry_rules[failure6-expected6] PASSED           [ 84%]
tests/test_llm.py::test_retry_rules[404-expected7] PASSED                [ 85%]
tests/test_llm.py::test_retry_rules[400-expected8] PASSED                [ 86%]
tests/test_llm.py::test_retry_rules[401-expected9] PASSED                [ 87%]
tests/test_llm.py::test_retry_rules[403-expected10] PASSED               [ 89%]
tests/test_llm.py::test_retry_can_succeed_and_client_is_reused PASSED    [ 90%]
tests/test_llm.py::test_hanging_main_model_leaves_time_for_backup PASSED [ 91%]
tests/test_llm.py::test_overall_deadline PASSED                          [ 92%]
tests/test_validation.py::test_invalid_messages_are_rejected[] PASSED    [ 93%]
tests/test_validation.py::test_invalid_messages_are_rejected[ ] PASSED   [ 94%]
tests/test_validation.py::test_invalid_messages_are_rejected[   \n\t  ] PASSED [ 95%]
tests/test_validation.py::test_invalid_messages_are_rejected[message3] PASSED [ 96%]
tests/test_validation.py::test_valid_messages_are_kept_exactly[a] PASSED [ 97%]
tests/test_validation.py::test_valid_messages_are_kept_exactly[message1] PASSED [ 98%]
tests/test_validation.py::test_valid_messages_are_kept_exactly[  def f():\n      pass\n] PASSED [100%]

=============================== warnings summary ===============================
../v/lib/python3.13/site-packages/fastapi/testclient.py:1

================================ tests coverage ================================
_______________ coverage: platform linux, python 3.13.18-final-0 _______________

Name                Stmts   Miss  Cover   Missing
-------------------------------------------------
app/__init__.py         0      0   100%
app/auth.py            24      0   100%
app/cache.py           25      0   100%
app/clients.py         38      1    97%   56
app/config.py          22      0   100%
app/database.py        35      0   100%
app/limiter.py         37      0   100%
app/llm.py             87      4    95%   87, 111-113
app/main.py            57      0   100%
app/service.py         36      0   100%
evals/__init__.py       0      0   100%
evals/run.py           66      7    89%   43, 60, 75-76, 79-80, 89
-------------------------------------------------
TOTAL                 427     12    97%
======================== 91 passed, 1 warning in 3.89s =========================
```
