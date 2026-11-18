# ============================================================================
# ROBLOXAI | STEP 18.5I REVIEWED OFFLINE SOURCE INVENTORY
# File: server/offline_checks/step18_5i_manifest.py
# Version: 0.1.1 (explicit reviewed inventory revision)
# Purpose: LF-normalized byte fingerprints for reproducible offline checks.
# Notes: Inventory is not signed provenance, a sandbox or write authority.
# ============================================================================
BASELINE_COMMIT = 'f4803b3708eb5174becbc2be88eccffc15b5b6f3'
INVENTORY_REVISION = '2026-11-18-reviewed-http-fixture'
# These are reviewed fixture/report changes, not a new runtime trust contract.
# The historical baseline stays identifiable and further drift still blocks.
REVIEWED_SOURCE_DELTAS = {
    'server/tests/test_scoped_v2_shadow_http.py': {
        'previous_sha256': '34422b85ea06fbf1daa6de4ea2bd9b54bdca1c96db6530a88126a07659c95e73',
        'current_sha256': '4c02b13632bde3d8bc86b4d3de8b063dc492333292b6d05e278ea857d7666975',
        'review': 'Complete-frame client coalescing; all nine test functions and strict assertions retained.',
    },
    'server/offline_checks/step18_5i_acceptance.py': {
        'previous_sha256': '50d36b510b4d27205ab540f54eedd5009a1e5ed0e60d4eb0b5a776187c8c6f3f',
        'current_sha256': '6112b60a3c7f9a03b783067f6095dab820bcd149609c2523ef4cc8243bf7e56c',
        'review': 'Expose the reviewed inventory revision in reports; validation and authority flags retained.',
    },
}
SOURCE_PINS = {'server/app/services/readonly_bridge_snapshot.py': 'aa48c960a220a432300ca12eaafc23bfedacd81c4714f7531f9642b0449104c7',
 'server/app/services/scoped_epoch_envelope_model.py': 'cae030a45fabc5094642d8cd09b793d6e5dbaf02e4eed7bcf6c25fe4a58eed9a',
 'server/app/services/scoped_session_boundary_model.py': '3c962f4122d857093804fb01027cadcd89184e05b3e48076bdb3a07a48b45aad',
 'server/app/services/scoped_v2_fault_coverage_report.py': '7b4dd52309e63a42f9bacf85576a8e209de7e22865eb5b5af94cc0af4f84b878',
 'server/app/services/scoped_v2_host_role_correlation.py': 'a6b1ce49e5fc3af55d81278dcf5a4e8669ecb2ec1ffc74fe71bc6fa28b9eacb0',
 'server/app/services/scoped_v2_lifecycle_fault_model.py': '36ae5194cafa1105ff51eaee696fbe1a67b44123e926bd659558a4b4b4a2df75',
 'server/app/services/scoped_v2_shadow_binding.py': 'c27cfe62dd5a472d2278467dcafe1f23fbc1c3aaacd6023ee4c32042933c0276',
 'server/app/services/scoped_v2_shadow_continuity.py': '26a26f59d97e51ab542f94329a3499652bd4a18eb4269dfd2466a40bdb34555b',
 'server/app/services/scoped_v2_wire_contract.py': '963f3639cb90419a11b418e416537c9961ab6fe4c12ad3b07bc121c9d46c1eca',
 'server/app/tools/scoped_v2_shadow_transport.py': '909ddd01e58dc78222407c655e4d04f1f7fb901ea938cc709ad257a3a231c32e',
 'server/app/tools/studio_bridge.py': '2e1ff91e7dc1a6dd6366b3163060a119faf87ac8e00cc2e4e0e615aa3bcdb80c',
 'server/app/tools/studio_contract.py': '4f498761b4ab9e2fa06d7a5daabee626f12d79b88bfa2e70a80eba11269e5b73',
 'server/offline_checks/__init__.py': 'aa3f4f2c0edd7253845e94af0b139753133fe045e4bbee9d74643c8fe3cddf3c',
 'server/offline_checks/scoped_v2_execution.py': 'b1e184ecaa04ab269b176f80e558b155b6bd808937ad8d8659d16576f66f1749',
 'server/offline_checks/step18_5i_acceptance.py': '6112b60a3c7f9a03b783067f6095dab820bcd149609c2523ef4cc8243bf7e56c',
 'server/tests/test_readonly_bridge_snapshot.py': 'bdaef7277f9b3168ee39af140f8d287a91ab6f05d14b3746b075030429c9b300',
 'server/tests/test_scoped_epoch_envelope_model.py': 'a6950b778fc0e00f5a4631bcd13418841c113e8e54b54fcac544bdba4c229173',
 'server/tests/test_scoped_session_boundary_model.py': '5b85a9a682d67b9d2c764cf3e5ffa76a0f186c3b6bed70f679152cdc5db81fbd',
 'server/tests/test_scoped_v2_execution_evidence.py': '4fab2e2c016bcb71f33b41e9f24ba6d3dabf3ebb7ddc0a420b0d082998eda30b',
 'server/tests/test_scoped_v2_fault_coverage_cli.py': 'd36ec459b0de41afcbafbda54952a078739f2c4478bbe9ebbcf06e661eaea278',
 'server/tests/test_scoped_v2_fault_coverage_report.py': '2759631fff1044efa49cd308a2044a6af7418aed406e921b4810c8532e2d9d80',
 'server/tests/test_scoped_v2_host_role_correlation.py': '9d4acdf8b20569bc047fdc17077a5b68badc50e57fe2d923b403d8548b8c0fae',
 'server/tests/test_scoped_v2_lifecycle_fault_injection.py': '2001e9f40e68f1e9b6ce5f01ee2f27505f9e9b891221327f119845b5f09968bf',
 'server/tests/test_scoped_v2_lifecycle_fault_model.py': '0e6a809465df708f5242987f096d7c28776ff5585ffad64d8af210035a6e8b48',
 'server/tests/test_scoped_v2_shadow_binding.py': 'cd51d03a8aa3fa558a6d8b173f149690d424ee6ac9d2f351f82fc203cea506ac',
 'server/tests/test_scoped_v2_shadow_cli.py': '43089270514e073ea78b7b61177bc14aa554c3409737a7bed3734280c6d9f2b7',
 'server/tests/test_scoped_v2_shadow_continuity.py': 'ac666e6641cd62844ce87c8239043608c17800652dda435b57582496c3c32925',
 'server/tests/test_scoped_v2_shadow_http.py': '4c02b13632bde3d8bc86b4d3de8b063dc492333292b6d05e278ea857d7666975',
 'server/tests/test_scoped_v2_shadow_transport.py': '76f156d6ed9b8238d143bfd2c127ddecaa0d0b6e71551cb1adecec2e6392100a',
 'server/tests/test_scoped_v2_wire_contract.py': '8426fd7ea19442db7501a39f58b6eae1deef315c946e1a1377fc1fda76b4a39c',
 'server/tests/test_step18_5i1_h22_static_guard.py': '09e2612d28baca5ba73f7b1e635da0146d2d33bf1f39e50473c31cba3e306c27',
 'server/tests/test_step18_5i2_contract_static_guard.py': '3ffc05f5c9db3f92ca6797618cb91a17127381623f926ca37f5958bbdd3ba24e',
 'server/tests/test_step18_5i3a_legacy_static_guard.py': 'cbe46359806b82d169249750c222bbbb71ad1277a224f885f8ffd386ed07d459',
 'server/tests/test_step18_5i3b2_shadow_static.py': 'a2f1867341de7d656bc800672a3308c6d613e364e1089a5f6d413d4726625baa',
 'server/tests/test_step18_5i3b_shadow_static.py': '80e241b270e3fdc2f454f392b86a9b9e9c7d9b858579eca6f4be80d605d1bb8d',
 'server/tests/test_step18_5i3c_static_guard.py': 'b5d78b6adf3596985dd230b9c6f60494eedb8c561ae5edffd6bee4a5ca5d2e3c',
 'server/tests/test_step18_5i3d_static_guard.py': '531720cda997bd5248a3cbfac5078b9c8b4ae8c54d8cbd1a42bd897a986fd202',
 'server/tests/test_step18_5i3e_static_guard.py': '08df81240c5cc2d09921ec71503ada2325da1aab50770d50ac3895e57b8581ec',
 'server/tests/test_step18_5i3f_static_guard.py': '0d22cff38b4e94351367c7807f447c0cd07396a89578c9662758f7fe63714dbe',
 'server/tests/test_step18_5i3g_static_guard.py': '45a8864cd7b95c4e18dceab26dadc6445e9632a5fe1e151197e5f916fb292007',
 'server/tests/test_step18_5i_offline_acceptance.py': '5712b2a3805ae8086accef4060eb174f04e40c72d8a37ef84b0a33f398c252d8',
 'server/tests/test_step18_5i_offline_cli.py': 'f95dcea50c11d4d5428ffff6078c29388eb63f2cce4dfdde8ac6fce385270e7e',
 'server/tests/test_step18_5i_offline_static_guard.py': 'ebbbf2b23a6b204cbb72a61e5336edfe25710e2ffb5657b37bbc46e69cab00c9',
 'server/try_scoped_v2_fault_coverage.py': '1536a80a248088d47c600f06cdfe2f4d8dea99d413de9e6a3292f8c1c7567162',
 'server/try_scoped_v2_shadow.py': '171516054b780bad7bae53e812dc8636f7a9f631b564b62fd325754722911003',
 'server/try_step18_5i_acceptance.py': 'bab0461d9f906ebaa55fec32b302a2edbcdee5e495c2df22fb1045c40e5bfcc6',
 'studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua': '40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6',
 'studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua': '7b043b54ba8ad2363602b535f20116893482e0061754fbd9e063844bc3896208'}
