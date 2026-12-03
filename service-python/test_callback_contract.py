import unittest

from app.services.callback_service import canonical_json, generate_signature


class CallbackContractTest(unittest.TestCase):

    def test_canonical_json_and_signature_should_match_expected_hash(self):
        payload = {
            "jobId": "job-123",
            "workflowId": 7,
            "status": "COMPLETED",
            "progress": 100,
            "message": "completed",
            "metrics": {
                "mAP": 0.88,
                "precision": 0.91,
                "recall": 0.86,
            },
            "resultFile": {
                "fileName": "job-123_result.json",
                "filePath": "D:/results/job-123_result.json",
            },
            "errorMessage": None,
        }

        expected_json = (
            "{\"errorMessage\":null,\"jobId\":\"job-123\",\"message\":\"completed\","
            "\"metrics\":{\"mAP\":0.88,\"precision\":0.91,\"recall\":0.86},"
            "\"progress\":100,\"resultFile\":{\"fileName\":\"job-123_result.json\","
            "\"filePath\":\"D:/results/job-123_result.json\"},"
            "\"status\":\"COMPLETED\",\"workflowId\":7}"
        )
        expected_sign = "19276390c9217002fdb5c8fdaf8406d20ca256b05739837e77595ffca72705bf"

        self.assertEqual(expected_json, canonical_json(payload))
        self.assertEqual(expected_sign, generate_signature(payload, "archive_fixture_callback_only"))

    def test_signature_should_change_when_payload_changes(self):
        payload = {
            "jobId": "job-123",
            "workflowId": 7,
            "status": "FAILED",
            "progress": 0,
            "message": "failed",
            "metrics": None,
            "resultFile": None,
            "errorMessage": "mock failure",
        }

        original_sign = generate_signature(payload, "archive_fixture_callback_only")
        changed_payload = dict(payload)
        changed_payload["errorMessage"] = "another failure"

        self.assertNotEqual(original_sign, generate_signature(changed_payload, "archive_fixture_callback_only"))


if __name__ == "__main__":
    unittest.main()
