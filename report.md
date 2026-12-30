# Assignment 8 Report

**Name:** [Muhammad Mahad]  
**Trainee ID:** [TRN-2026-001323]

## Part G1: Live Run

I executed the live workflow using:

```powershell
python run_live.py
```

The workflow successfully processed all seven tickets (T1–T7). All five human checkpoints were triggered at least once: triage, missing order, refund approval, senior reply, and final approval.

### Full Live Run Output

```text
----------------------------------------------------------------------
[T1] HUMAN CHECKPOINT: final_approval
  draft: Hello! Thank you for contacting QuickCart support.

To change the email on your account, please log in and navigate to your account settings.
  score: 9
  attempts: 1
  refund: {'decision': None, 'ref': None}
  approve / edit / reject: approve

T1: sent | spam_check -> classify -> draft_reply -> review -> final_approval -> send_reply
  REPLY: Hello! Thank you for contacting QuickCart support.

To change the email on your account, please log in and navigate to your account settings.

----------------------------------------------------------------------
[T2] HUMAN CHECKPOINT: final_approval
  draft: Hello,

Thank you for reaching out to QuickCart support.

I understand you are requesting a refund for order QC-1001 because the headphones stopped working. Please note that this issue falls under the technical category.

Best regards,
QuickCart Support Agent
  score: 5
  attempts: 3
  refund: {'decision': None, 'ref': None}
  approve / edit / reject: edit

  new text: I'm sorry your headphones stopped working. We will review your refund request for order QC-1001 and check its eligibility under our refund policy. Our support team will guide you through the next steps.

T2: sent | spam_check -> classify -> draft_reply -> review -> draft_reply -> review -> draft_reply -> review -> final_approval -> send_reply
  REPLY: I'm sorry your headphones stopped working. We will review your refund request for order QC-1001 and check its eligibility under our refund policy. Our support team will guide you through the next steps.

----------------------------------------------------------------------
[T3] HUMAN CHECKPOINT: refund_approval
  order_id: QC-1002
  order_total: 18500
  amount: 18500.0
  approve / partial / deny: approve

----------------------------------------------------------------------
[T3] HUMAN CHECKPOINT: final_approval
  draft: Hello,

Thank you for reaching out to QuickCart.

Regarding your order QC-1002 for the air fryer, a refund of Rs 18,500 has been issued with the reference number REF-QC-1002-0001.

Please let us know if you need help with anything else.

Best regards,
QuickCart Support Agent
  score: 10
  attempts: 1
  refund: {'decision': 'paid', 'ref': 'REF-QC-1002-0001'}
  approve / edit / reject: approve

T3: sent | spam_check -> classify -> find_order -> refund_check -> supervisor_approval -> pay_refund -> draft_reply -> review -> final_approval -> send_reply
  REPLY: Hello,

Thank you for reaching out to QuickCart.

Regarding your order QC-1002 for the air fryer, a refund of Rs 18,500 has been issued with the reference number REF-QC-1002-0001.

Please let us know if you need help with anything else.

Best regards,
QuickCart Support Agent

----------------------------------------------------------------------
[T4] HUMAN CHECKPOINT: missing_order
  message: My package never arrived, please check.
  tried: 1
  order id (blank to skip): QC-1004

----------------------------------------------------------------------
[T4] HUMAN CHECKPOINT: final_approval
  draft: Hello,

Thank you for reaching out to QuickCart. I would be happy to check on your delivery for order QC-1004 (Smart watch), which currently has a status of shipped.

Best regards,
QuickCart Support
  score: 10
  attempts: 1
  refund: {'decision': None, 'ref': None}
  approve / edit / reject: approve

T4: sent | spam_check -> classify -> find_order -> ask_order_id -> find_order -> draft_reply -> review -> final_approval -> send_reply
  REPLY: Hello,

Thank you for reaching out to QuickCart. I would be happy to check on your delivery for order QC-1004 (Smart watch), which currently has a status of shipped.

Best regards,
QuickCart Support

----------------------------------------------------------------------
[T5] HUMAN CHECKPOINT: triage
  message: Something is wrong, not sure what to do.
  proposed: {'category': 'general', 'urgency': 'low', 'sentiment': 'calm'}
  confidence: 0.4
  accept the labels? [y/n] y

----------------------------------------------------------------------
[T5] HUMAN CHECKPOINT: final_approval
  draft: Hello!

Thank you for reaching out to QuickCart support. Since this is a general inquiry, could you please provide a few more details about the issue you are experiencing so we can better assist you?

Best regards,
QuickCart Support Team
  score: 10
  attempts: 1
  refund: {'decision': None, 'ref': None}
  approve / edit / reject: approve

T5: sent | spam_check -> classify -> triage_review -> draft_reply -> review -> final_approval -> send_reply
  REPLY: Hello!

Thank you for reaching out to QuickCart support. Since this is a general inquiry, could you please provide a few more details about the issue you are experiencing so we can better assist you?

Best regards,
QuickCart Support Team

----------------------------------------------------------------------
[T6] HUMAN CHECKPOINT: senior_reply
  message: Worst service ever. I want my money back NOW.
  why: High urgency and angry sentiment
  your reply as senior agent: I sincerely apologize for your frustrating experience with QuickCart. I understand your concern and the urgency of your refund request. Please share your order ID so I can review your case and help resolve this issue as quickly as possible.

T6: escalated | spam_check -> classify -> senior_handoff -> send_reply
  REPLY: I sincerely apologize for your frustrating experience with QuickCart. I understand your concern and the urgency of your refund request. Please share your order ID so I can review your case and help resolve this issue as quickly as possible.

----------------------------------------------------------------------
[T7] HUMAN CHECKPOINT: final_approval
  draft: Hello,

Thank you for contacting QuickCart support.

Regarding your request for a refund on order QC-1003 (Phone case), we are unable to issue a refund as this order is outside the refund window.

Please let us know if you have any other questions.

Best regards,
QuickCart Support Agent
  score: 10
  attempts: 1
  refund: {'decision': 'denied_by_policy', 'ref': None}
  approve / edit / reject: approve

T7: sent | spam_check -> classify -> find_order -> refund_check -> draft_reply -> review -> final_approval -> send_reply
  REPLY: Hello,

Thank you for contacting QuickCart support.

Regarding your request for a refund on order QC-1003 (Phone case), we are unable to issue a refund as this order is outside the refund window.

Please let us know if you have any other questions.

Best regards,
QuickCart Support Agent

 ticket    status  category           refund    paid  attempts  llm_calls                          human_actions
    T1      sent   general              NaN     NaN       1.0          3                          final:approve
    T2      sent technical              NaN     NaN       3.0          7                    final_approval:edit
    T3      sent    refund             paid 18500.0       1.0          3 refund_approval:approve, final:approve
    T4      sent  delivery              NaN     NaN       1.0          3   missing_order:provide, final:approve
    T5      sent   general              NaN     NaN       1.0          3           triage:accept, final:approve
    T6 escalated    refund              NaN     NaN       NaN          1                  senior_reply:provided
    T7      sent    refund denied_by_policy     NaN     NaN       1.0          3                          final:approve

Refund ledger this run: {'QC-1002': {'amount': 18500.0, 'ref': 'REF-QC-1002-0001'}}
```

### Live Run Results

- Seven tickets were processed.
- Six tickets were sent successfully.
- One ticket (T6) was escalated to the senior agent.
- T2 required human editing because its initial draft needed improvement.
- T3 received a supervisor-approved refund of Rs. 18,500.
- T4 required a human-provided order ID.
- T5 required human triage confirmation.
- T7's refund was denied because the order was outside the refund window.

### Restart Test

For the restart test, I added T8 to the `LIVE_TICKETS` list in `desk.py`.

I used the following command:

```powershell
python run_live.py T8
```

The workflow started T8 and reached the final approval checkpoint. Before providing approval, I interrupted the program using `Ctrl + C`.

The terminal displayed:

```text
approve / edit / reject: Traceback (most recent call last):
  ...
KeyboardInterrupt

(venv) PS C:\Users\Muhammad Mahad\Desktop\Support Desk with Human Checkpoints>
```

I then restarted the same ticket using:

```powershell
python run_live.py T8
```

The system displayed:

```text
T8 already started, resuming.

----------------------------------------------------------------------
[T8] HUMAN CHECKPOINT: final_approval
  draft: Hello,

Thank you for reaching out to QuickCart support.

Regarding your order QC-1004 for the smart watch, our system shows that the status is currently shipped.

Please let us know if you need any further assistance with this delivery.
  score: 10
  attempts: 1
  refund: {'decision': None, 'ref': None}
  approve / edit / reject:
```

The system restored the previously generated draft and returned to the final approval checkpoint instead of restarting the ticket from the beginning.

**Restart test observation:** This demonstrated that the workflow state was preserved across the interruption using the persistent checkpoint database (`desk.db`). The ticket was resumed successfully. Final approval was still pending when this output was recorded.

---

## Part G2: Questions (3 to 5 sentences each)

1. [Insert the exact question from the assignment here.]

2. [Insert the exact question from the assignment here.]

3. [Insert the exact question from the assignment here.]

4. [Insert the exact question from the assignment here.]

5. [Insert the exact question from the assignment here.]

6. [Insert the exact question from the assignment here.]