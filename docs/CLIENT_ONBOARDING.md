# Client onboarding

How to take a client from the first call to daily use. Setting up takes minutes. Most of the time goes to the client's own decisions, so ask for those early.

| Step | The client | You | Done when |
|---|---|---|---|
| 1. See it | Brings the HR head and one recruiter | Show the [demo](DEMO_SCRIPT.md) in about 30 minutes, then leave them the address and password | They name the first team and two or three openings |
| 2. Agree | Fills in the form below | Send the agreement with price, support hours and [current limits](#tell-the-client-before-they-sign) | Both have signed |
| 3. Set up | Adds a DNS record, only if they want their own address | Run `hirelocal add` and send the sign-in link | The administrator has signed in |
| 4. Practise | Recruiters work with the invented applicants in the demo | Watch one recruiter do the daily routine and note what was unclear | Each recruiter has done it once alone |
| 5. Check | Approves details, privacy notice and openings | Go through the [go-live check](#go-live-check) together | Every line has a name and a date |
| 6. Start | Publishes the openings and shares the links | Call after the first day and the first week | HR works from the list every day |

## Send the client page first

The client page explains the product with real screens, the six steps, what the client has to prepare, how the data is kept and the limits. Its source is in [client-page](client-page/index.html).

- **As a link.** Share the claude.ai artifact made from it, or put the folder on any web host.
- **Keep it true.** It describes the hosting in [this guide](HOSTING.md). If you host differently, change the section about data.
- **It refers to your agreement.** So the agreement has to say: price and support hours, where the server and the copies are, who on your side may open the client's data and when, the limits below, and what happens to the data at the end.

## Form to send

```text
Company name, as applicants should see it:
HR email shown to applicants:
Office address, and a map link if you have one:
WhatsApp number for questions (optional):
One line about the company (optional):
Web address, ours (yourname.hire.example.in) or your own (careers.yourcompany.in):

Administrator, name and work email:
Second administrator, name and work email:
Recruiters, name and work email of each. Who may import files?

For each opening: title, the work, requirements, salary, incentives,
hours and weekly off, training, and one question to ask applicants:

Days until an application is due for a deletion review:
Your privacy text, or a link to it:
Who answers people who ask to see, correct or delete their data:

Job boards you use. For each, does your contract allow you to export and
store applications? For how many days? Contract reference:
```

## Set up

1. Run `sudo hirelocal add <name> <address> <administrator email> "<Company>"`. [Hosting](HOSTING.md#add-a-client) has an example.
2. Send the link it prints to the administrator. It works once and expires after three days. If it expires, `sudo hirelocal password-link <name> <email>` makes a new one.
3. The administrator signs in and follows **Set up your workspace** on the first page. It covers workplace details, the first opening and the team. Each person gets their own link.

### Message with the link

```text
Your HireLocal workspace is ready.

1. Open this link within three days and choose a password: <link>
2. Follow the steps under "Set up your workspace". Allow 30 minutes.
3. Under Team, add your recruiters and send each of them their own link.

Please do not enter real applicants yet. We will go through the go-live check together on <date>.
Questions: <your phone and hours>
```

## The daily routine to teach

1. Open the list. The boxes at the top are the work for today: **Awaiting contact**, **Interested**, **Exercises to review** and **Awaiting booking**.
2. Call or message the person from your own phone or email. Record the outcome and interest on their page.
3. If details are missing, choose **Ask for missing details**. The app makes a private link. Send it yourself.
4. Invite suitable people to the customer conversation exercise. Read the answers and record your view. The app gives no score.
5. Offer interview times. The person books on their phone.
6. Record who came, who joined and who stayed. Reports use only what was recorded.

The [HR guide](USER_GUIDE_HR.md) explains each page.

## Go-live check

No real applicants until every line is done. Write a name and a date beside each.

- [ ] The client's legal adviser has approved the privacy notice, the deletion period and your agreement to hold their data.
- [ ] Each person has their own account, and there are two administrators.
- [ ] The Hindi and Kannada text was read by a native speaker, or the client uses English only.
- [ ] For each job board, the contract allows exports. You ran `sudo hirelocal allow-imports <name>`, and the administrator confirmed the source under Integrations.
- [ ] The last night ended well, the second copy is arriving, and somebody restored a copy on a spare server this month.
- [ ] Somebody is named to receive alerts. The client knows whom to call and when.
- [ ] On a phone, at the client's address, one of you applied for an opening, received an invitation, did the exercise and booked a time. The test application was erased.

The [launch checklist](LAUNCH_CHECKLIST.md) goes deeper for larger clients.

## Tell the client before they sign

- The app sends nothing by itself. HR sends every link and message.
- Apna and WorkIndia are not connected live. HR uploads the file it exports from them.
- There is no score, ranking or automatic decision about a person.
- Sign-in uses a password. Two-step sign-in does not exist yet.
- Every recruiter in the company sees all its applications.
- Only the text of an uploaded résumé is kept, not the file. Files are not scanned for viruses.
- If the server is lost, up to one day of work can be lost.
- The practice conversations are invented and mention Yelahanka in Bengaluru. Changing them needs a developer.

## Later requests

| The client asks | Do this |
|---|---|
| A recruiter forgot the password | An administrator opens Team and makes a new link |
| Nobody can sign in as administrator | `sudo hirelocal password-link <name> <email>`, after you confirm who is asking |
| Somebody left the company | An administrator opens Team and disables them. They are signed out at once |
| A new web address | `sudo hirelocal address <name> <new> <old>`, and later once more with only the new one |
| All applications as a file | An administrator opens **Download as a spreadsheet** under the list and chooses **Full copy** |
| Old applications have to go | The list tells administrators how many passed the limit. They review them and erase them together. Imported ones are erased by themselves on the date of the job board's limit |
| A person wants their data deleted | HR confirms who is asking. An administrator opens the application and erases it |
| "We deleted something by mistake" | `sudo hirelocal restore <name> <file>`. Everything entered since that copy is undone, so agree on it first |

## When a client leaves

1. An administrator clears all filters, downloads the **Full copy** and confirms that it has as many people as the list shows. It holds everything recorded about each application. Job texts, costs and the activity log are not in it.
2. Agree on the last day in writing.
3. Run `sudo hirelocal remove <name>`. It deletes the data and the backups in both places. The saved settings lose the client the next night.
4. Remove the DNS record and confirm the deletion in writing.
