# Test results

Linux, Python 3.13.18. Model calls are faked.
```
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0 -- /tmp/v/bin/python
rootdir: /tmp/new
plugins: anyio-4.17.0, cov-7.1.0
collecting ... collected 80 items

tests/test_app.py::test_chat_is_logged_with_server_side_identity PASSED  [  1%]
tests/test_app.py::test_backup_model_is_used_when_main_times_out PASSED  [  2%]
tests/test_app.py::test_both_models_failing_is_logged_as_failure PASSED  [  3%]
tests/test_app.py::test_old_database_is_upgraded PASSED                  [  5%]
tests/test_app.py::test_database_failure_does_not_lose_the_answer PASSED [  6%]
tests/test_app.py::test_dashboard_page_and_data PASSED                   [  7%]
tests/test_app.py::test_mock_mode_without_provider_key PASSED            [  8%]
tests/test_auth_and_limits.py::test_bad_keys_are_refused_without_calling_the_model[] PASSED [ 10%]
tests/test_auth_and_limits.py::test_bad_keys_are_refused_without_calling_the_model[wrong-key-wrong-key-00] PASSED [ 11%]
tests/test_auth_and_limits.py::test_bad_keys_are_refused_without_calling_the_model[test-key-for-alice-00000] PASSED [ 12%]
tests/test_auth_and_limits.py::test_bad_keys_are_refused_without_calling_the_model[test-key-for-alice-000000x] PASSED [ 13%]
tests/test_auth_and_limits.py::test_missing_header_and_password_are_not_api_credentials PASSED [ 15%]
tests/test_auth_and_limits.py::test_no_configured_clients_means_closed PASSED [ 16%]
tests/test_auth_and_limits.py::test_changing_headers_does_not_bypass_the_limit PASSED [ 17%]
tests/test_auth_and_limits.py::test_global_limit PASSED                  [ 18%]
tests/test_auth_and_limits.py::test_window_expires_and_zero_limit_blocks PASSED [ 20%]
tests/test_auth_and_limits.py::test_keys_never_appear_in_responses_logs_or_database PASSED [ 21%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[alice] PASSED [ 22%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[alice:short] PASSED [ 23%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[:kkkkkkkkkkkkkkkkkkkk] PASSED [ 25%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[a:test-key-for-alice-000000,a:test-key-for-bob-11111111] PASSED [ 26%]
tests/test_auth_and_limits.py::test_bad_key_settings_are_rejected[a:test-key-for-alice-000000,b:test-key-for-alice-000000] PASSED [ 27%]
tests/test_auth_and_limits.py::test_password_checks PASSED               [ 28%]
tests/test_auth_and_limits.py::test_public_server_without_password_is_closed PASSED [ 30%]
tests/test_cache.py::test_whitespace_differences_are_different_questions[if x:\n    a()\nb()-if x:\n    a()\n    b()] PASSED [ 31%]
tests/test_cache.py::test_whitespace_differences_are_different_questions[a b-a\nb] PASSED [ 32%]
tests/test_cache.py::test_whitespace_differences_are_different_questions[a b-a  b] PASSED [ 33%]
tests/test_cache.py::test_whitespace_differences_are_different_questions[hi-hi ] PASSED [ 35%]
tests/test_cache.py::test_configuration_change_invalidates_cache[LLM_BASE_URL-http://other.test/v1/] PASSED [ 36%]
tests/test_cache.py::test_configuration_change_invalidates_cache[LLM_MODEL-main-2] PASSED [ 37%]
tests/test_cache.py::test_configuration_change_invalidates_cache[LLM_BACKUP_MODEL-backup-2] PASSED [ 38%]
tests/test_cache.py::test_configuration_change_invalidates_cache[LLM_REASONING_EFFORT-high] PASSED [ 40%]
tests/test_cache.py::test_configuration_change_invalidates_cache[SYSTEM_PROMPT-new prompt] PASSED [ 41%]
tests/test_cache.py::test_one_client_never_gets_anothers_cached_answer PASSED [ 42%]
tests/test_cache.py::test_fields_cannot_spill_into_each_other PASSED     [ 43%]
tests/test_cache.py::test_expired_entries_are_ignored_and_deleted PASSED [ 45%]
tests/test_concurrency.py::test_identical_requests_share_one_model_call PASSED [ 46%]
tests/test_concurrency.py::test_different_clients_or_messages_are_not_shared PASSED [ 47%]
tests/test_concurrency.py::test_shared_failure_reaches_everyone_and_is_not_remembered PASSED [ 48%]
tests/test_concurrency.py::test_one_caller_leaving_does_not_cancel_the_others PASSED [ 50%]
tests/test_evals.py::test_scoring PASSED                                 [ 51%]
tests/test_evals.py::test_bad_change_is_blocked PASSED                   [ 52%]
tests/test_evals.py::test_unfinished_runs_are_not_scored PASSED          [ 53%]
tests/test_llm.py::test_invalid_response_goes_to_backup[not json] PASSED [ 55%]
tests/test_llm.py::test_invalid_response_goes_to_backup[no choices] PASSED [ 56%]
tests/test_llm.py::test_invalid_response_goes_to_backup[empty choices] PASSED [ 57%]
tests/test_llm.py::test_invalid_response_goes_to_backup[wrong type] PASSED [ 58%]
tests/test_llm.py::test_invalid_response_goes_to_backup[missing content] PASSED [ 60%]
tests/test_llm.py::test_invalid_response_goes_to_backup[null content] PASSED [ 61%]
tests/test_llm.py::test_invalid_response_goes_to_backup[empty content] PASSED [ 62%]
tests/test_llm.py::test_invalid_response_goes_to_backup[blank content] PASSED [ 63%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[not json] PASSED [ 65%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[no choices] PASSED [ 66%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[empty choices] PASSED [ 67%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[wrong type] PASSED [ 68%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[missing content] PASSED [ 70%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[null content] PASSED [ 71%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[empty content] PASSED [ 72%]
tests/test_llm.py::test_invalid_response_from_both_is_a_failure[blank content] PASSED [ 73%]
tests/test_llm.py::test_retry_rules[429-expected0] PASSED                [ 75%]
tests/test_llm.py::test_retry_rules[500-expected1] PASSED                [ 76%]
tests/test_llm.py::test_retry_rules[502-expected2] PASSED                [ 77%]
tests/test_llm.py::test_retry_rules[503-expected3] PASSED                [ 78%]
tests/test_llm.py::test_retry_rules[504-expected4] PASSED                [ 80%]
tests/test_llm.py::test_retry_rules[failure5-expected5] PASSED           [ 81%]
tests/test_llm.py::test_retry_rules[failure6-expected6] PASSED           [ 82%]
tests/test_llm.py::test_retry_rules[404-expected7] PASSED                [ 83%]
tests/test_llm.py::test_retry_rules[400-expected8] PASSED                [ 85%]
tests/test_llm.py::test_retry_rules[401-expected9] PASSED                [ 86%]
tests/test_llm.py::test_retry_rules[403-expected10] PASSED               [ 87%]
tests/test_llm.py::test_retry_can_succeed_and_client_is_reused PASSED    [ 88%]
tests/test_llm.py::test_hanging_main_model_leaves_time_for_backup PASSED [ 90%]
tests/test_llm.py::test_overall_deadline PASSED                          [ 91%]
tests/test_validation.py::test_invalid_messages_are_rejected[] PASSED    [ 92%]
tests/test_validation.py::test_invalid_messages_are_rejected[ ] PASSED   [ 93%]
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
app/clients.py         24      0   100%
app/config.py          20      1    95%   27
app/database.py        29      0   100%
app/limiter.py         25      0   100%
app/llm.py             76      1    99%   86
app/main.py            56      0   100%
app/service.py         32      0   100%
evals/__init__.py       0      0   100%
evals/run.py           66      7    89%   43, 60, 75-76, 79-80, 89
-------------------------------------------------
TOTAL                 377      9    98%
======================== 80 passed, 1 warning in 3.04s =========================
```
