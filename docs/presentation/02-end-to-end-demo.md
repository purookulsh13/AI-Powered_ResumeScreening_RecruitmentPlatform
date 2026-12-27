# End-to-end demo

**Target: 7 minutes 30 seconds.** Times include clicks, waiting and transitions.
Rehearse with the [recording checklist](README.md). Pause while entering credentials;
never show them, configuration files or unrelated records.

## 1. Opening and access request (0:55)

**Show on screen:** Sign-in page, then the empty **Request HR access** form.

**Say:**

> I am going to take a synthetic application from an access request to a human-reviewed
> result. The application helps me find evidence; it does not make the hiring decision.
>
> From sign-in, I choose “Request HR access.” The form asks for my work and reporting
> details. I submit a fresh synthetic request using addresses from the privately configured
> allowed domain. I will pause recording while entering the credential.

**Action:** Pause, complete and submit the form, then resume on the generic response.
Do not claim the generic response proves a new request exists.

**Say:**

> This response is intentionally generic. The request must appear as pending for an
> Admin to review; it cannot be used to sign in before approval.

## 2. Admin approval and HR sign-in (0:55)

**Show on screen:** Admin **Users & Roles**, the synthetic Pending request and the
verification confirmation.

**Action:** Pause to sign in as Admin. Find the new request, select **Approve**, and
confirm only after reviewing the synthetic details. Show the Approved tab. Sign out;
pause to sign in as the newly approved HR user.

**Say:**

> As Admin, I can see the pending count and review the request. I confirm that I have
> verified the person before approving. Approval creates an active HR account; the app
> does not send an email. I now sign in as HR using the approved work email.

## 3. Create a job and upload one resume (1:00)

**Show on screen:** **Job Openings** and **Upload Resumes**.

**Action:** Create a synthetic job such as “Synthetic Reporting Engineer,” with Python as
a must-have, SQL as another selected skill, and a two-to-five-year experience range.
Choose the job, upload
[01-complete.pdf](../../test-data/synthetic/01-complete.pdf), and wait for its result.

**Say:**

> I create a job and select the skills from the catalog. The experience range is
> inclusive. Next, I upload one text-based synthetic PDF. The backend saves the application
> and attempts extraction and comparison. If the AI service fails, the screen says so;
> I can retry the failed step or enter details manually rather than claim a result.
>
> The fit label summarizes current must-have evidence. It is not a rejection or an
> instruction to shortlist.

## 4. Bulk upload and inspect evidence (1:05)

**Show on screen:** **Upload Resumes**, followed by **Review candidate**.

**Action:** Clear the finished queue. For the same job, choose
[02-missing-contact.pdf](../../test-data/synthetic/02-missing-contact.pdf) and
[03-no-stated-experience.pdf](../../test-data/synthetic/03-no-stated-experience.pdf).
Select **Upload and extract**, wait, and open **Review** for `02-missing-contact.pdf`.

**Say:**

> For bulk intake, I can select up to ten PDFs for one job. They are processed one at a
> time, with a separate result for each. Here I open the fixture with no stated contact.
>
> The review shows original extracted details, any verification state, the must-have
> result, and each skill comparison. I open the PDF and compare a displayed source line
> with the resume itself. A missing skill means “not found in resume,” not that the
> person lacks it. An unverified quote is a prompt for my review, not proof.

**Action:** Show only a result actually returned. If comparison failed or no verified
line is present, say so and demonstrate the retry or explain the limitation.

## 5. Correct, summarize and change status (1:15)

**Show on screen:** **HR corrections**, **Skill comparison**, **Evaluation summary**
and **Application status** on the same review.

**Action:** Enter a clearly synthetic contact for the missing-contact fixture, such as
`555-0102`, and save. This is a manually supplied test value, not text from the PDF.
If other required profile fields are missing, enter only values visible in the fixture.
Rerun the comparison if it is outdated. Generate the summary only when the profile is
complete and the comparison is current. Finally change the status to **In Review** and
show its history.

**Say:**

> This synthetic resume has no contact details. I can supply a synthetic phone number
> as an HR correction; it is not evidence from the resume. The original extraction
> remains separate from my correction.
>
> I check whether the comparison is current and rerun it if necessary. Then I generate
> a summary from the current results and verified evidence. The summary is produced by
> fixed code, not a new AI-written hiring recommendation.
>
> I choose “In Review” and save it myself. The history records the change. The fit label,
> comparison and summary do not change status automatically.

## 6. Filters and two edge cases (1:25)

**Show on screen:** **Applications** filters, then **Upload Resumes**.

**Action:** Return to Applications. Apply the demo job, **In Review** status and a
catalog skill such as Python; show the actual result and clear the filters. Optionally
show the experience filter. Then upload
[05-scanned-image-only.pdf](../../test-data/synthetic/05-scanned-image-only.pdf)
to the demo job and open its review.

**Say:**

> I can combine job, status and skill filters, inspect the displayed source evidence,
> and clear them to see the full list again.
>
> Here is the first edge case: this PDF is image-only. The app keeps the upload but
> reports that it cannot extract readable text. I can enter details manually; it has
> no OCR and cannot verify skills from text it cannot read.

**Action:** For the duplicate case, clear the upload queue, select the same PDF twice
before upload, and show that it is not added twice. If the first fixture's email was
verified on extraction, also try uploading that fixture again to the same job and show
the resulting block. If it was not verified, do not promise a block.

**Say:**

> The second edge case is duplication. Selecting the same file twice is ignored using
> its name, size and modification time. Separately, an upload with a verified email
> can be blocked if that candidate already has an application for this job. Neither
> check is general content-based duplicate-resume detection, and a missing email can
> leave duplicates undetected.

## 7. Admin views and closing (0:55)

**Show on screen:** Admin **Overview**, **Users & Roles**, **Jobs Management**,
**Audit Logs** and **Reports & Analytics**, using synthetic records.

**Action:** Sign out; pause to sign in as Admin. Briefly show the views and an audit
filter. Do not open unrelated records or expose credentials.

**Say:**

> The Admin workspace shows account requests, aggregate activity, job management,
> audit logs and reports. The audit view uses readable actions and filters; historical
> activity before auditing began is not reconstructed. Candidate review remains an HR
> workflow, with a separate limited hired report for Admin.
>
> This was a synthetic demonstration. Live AI results can vary, scanned resumes need
> manual entry, and duplicate detection has limits. My next step is to repeat these
> checks in a clean demo environment and verify the evidence before relying on any result.
