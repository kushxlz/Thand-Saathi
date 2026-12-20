# ❄️ Thand Saathi — AI-Powered Winter Safety & Caregiver Coordination

**A little warmth. A little reassurance. A safer winter.**

Thand Saathi is an AWS-powered winter safety and remote-care coordination platform designed to help protect vulnerable individuals during extreme cold weather, particularly elderly people and those living alone.

It continuously monitors local weather conditions, evaluates cold-related environmental risk, and initiates proactive safety check-ins through Telegram. If someone does not respond or requests help, the system automatically escalates the situation to their designated caretaker.

Rather than waiting for an emergency to happen, Thand Saathi aims to identify potential danger early and keep caregivers connected to the people they care about.

> Built for **Amazon Winter Hacks 2026**.  
> Risk assessments are decision-support signals and are not medical diagnoses or substitutes for emergency services.

---

## 🌨️ The Problem

Cold waves can create serious risks for elderly individuals, people with limited mobility, and those living alone.

Some of the most vulnerable people may not have someone physically present to notice when they are struggling. Meanwhile, family members and caregivers may live far away and cannot continuously monitor their well-being.

Traditional approaches often depend on someone manually checking in or noticing an emergency after it has already occurred.

**Thand Saathi addresses three important gaps:**

- **Lack of continuous awareness:** Caregivers may not know when environmental conditions become dangerous.
- **Delayed intervention:** A vulnerable individual may need assistance but be unable to communicate immediately.
- **Disconnected caregiving:** Families need a simple, reliable way to coordinate safety check-ins remotely.

## 💙 Our Solution

Thand Saathi combines deterministic environmental risk assessment, automated workflows, AI-assisted communication, and Telegram-based interactions into a single safety coordination system.

The platform follows a proactive care cycle:

1. **Monitor:** Periodically retrieve local weather and environmental information.
2. **Assess:** Calculate a cold-weather risk level using a deterministic risk engine.
3. **Check in:** Initiate a Telegram safety check-in when conditions or a manual request warrant one.
4. **Respond:** Allow the individual to confirm that they are okay or request help.
5. **Escalate:** Notify the caretaker when help is requested or a check-in receives no response.

The goal is simple: make remote caregiving more proactive, structured, and responsive.

---

## ✨ Key Features

### 1. Environmental Monitoring

- Retrieves current weather information using the Open-Meteo API.
- Tracks relevant environmental indicators such as temperature, apparent temperature, wind, and daily minimum temperature.
- Incorporates air-quality information into environmental assessment.
- Maintains environmental observations and processing history.

### 2. Deterministic Cold-Risk Assessment

Thand Saathi uses a rule-based risk engine to evaluate environmental conditions alongside individual vulnerability information.

Relevant inputs include:

- Age
- Whether the person lives alone
- Heating arrangements
- Environmental temperature
- Apparent temperature and wind conditions
- Air-quality information
- Data freshness

The system categorizes risk into four levels:

| Risk level | Interpretation |
|---|---|
| LOW | No significant risk detected by the current model |
| MODERATE | Increased attention and monitoring recommended |
| HIGH | Elevated environmental risk requiring closer attention |
| SEVERE | Serious environmental risk requiring prompt attention |

Risk assessment is deliberately deterministic and separate from generative AI. This makes the core decision process more predictable, explainable, and testable.

### 3. Automated Telegram Check-ins

When the risk engine identifies conditions warranting a check-in, Thand Saathi can initiate an automated Telegram interaction.

The individual receives two response options:

- ✅ **I'm okay** — confirms their safety.
- 🆘 **I need help** — requests assistance.

Manual check-ins can also be initiated by the caretaker through the dashboard or the Telegram interaction.

### 4. Caregiver Escalation

Thand Saathi uses an event-driven workflow to handle responses and non-responses.

- A positive confirmation is recorded and communicated to the caretaker.
- A help request triggers an escalation.
- If the individual does not respond before the configured timeout, the system escalates to the caretaker.
- Failed check-in delivery is handled through the workflow's failure path.

This ensures that an unanswered check-in is treated as an event requiring attention rather than simply disappearing.

### 5. Nearby Hospital Discovery

When an escalation requires additional assistance, the system can look up nearby healthcare facilities using AWS location services.

This provides caregivers with additional contextual information that may help them coordinate assistance.

Hospital discovery is informational; it does not automatically dispatch emergency services or guarantee facility availability.

### 6. AI-Assisted Communication

Amazon Bedrock can be used to generate contextual, human-readable check-in and notification messages.

The AI component focuses on communication rather than making the underlying safety decision.

A deterministic template fallback supports message composition when the AI service is unavailable or not configured.

### 7. Dashboard and Check-in History

The web dashboard provides a central interface for managing registered individuals and initiating manual check-ins.

It also presents relevant status and event information, helping caregivers understand recent activity and follow up when needed.

---

## 🏗️ System Architecture

Thand Saathi follows a serverless, event-driven architecture built primarily on AWS.

```text
                   ┌──────────────────────┐
                   │   Amazon EventBridge │
                   │   Scheduled Trigger  │
                   └──────────┬───────────┘
                              │
                              ▼
                   ┌──────────────────────┐
                   │   Ingestion Lambda   │
                   └──────────┬───────────┘
                              │
                  ┌───────────┴───────────┐
                  ▼                       ▼
          ┌──────────────┐       ┌────────────────┐
          │  Open-Meteo  │       │  Air Quality   │
          │ Weather API  │       │     Data       │
          └──────┬───────┘       └───────┬────────┘
                 └───────────┬───────────┘
                             ▼
                  ┌──────────────────────┐
                  │  Deterministic Risk  │
                  │       Engine         │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │   Amazon DynamoDB    │
                  │ People / Events /    │
                  │      Check-ins       │
                  └──────────┬───────────┘
                             │
                      Check-in required?
                             │
                             ▼
                  ┌──────────────────────┐
                  │ AWS Step Functions   │
                  │  Workflow Execution  │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │  Amazon Bedrock      │
                  │  Message Composition │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │  Telegram Check-in   │
                  │   Send Lambda        │
                  └──────────┬───────────┘
                             │
                       User Response
                        /          \
                       ▼            ▼
                  I'M OKAY       NEED HELP
                       │            │
                       ▼            │
                 Confirmation       │
                       │            │
                       └─────┬──────┘
                             │
                  No reply / HELP /
                    delivery failure
                             │
                             ▼
                  ┌──────────────────────┐
                  │   Notification       │
                  │   & Escalation       │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │ Caretaker Telegram  │
                  │      Alert          │
                  └──────────────────────┘
```

### AWS Services

| AWS service | Responsibility |
|---|---|
| AWS Lambda | Executes ingestion, API, notification, webhook and message-composition logic |
| Amazon EventBridge | Triggers scheduled environmental monitoring |
| Amazon DynamoDB | Stores registered individuals, check-ins and event history |
| AWS Step Functions | Orchestrates check-ins, callback waiting, timeouts and escalation |
| Amazon Bedrock | Assists with contextual message generation |
| Amazon Location Service | Supports nearby healthcare facility discovery |
| Amazon API Gateway | Exposes backend endpoints to the web dashboard |
| AWS SAM | Infrastructure definition, packaging and deployment |

### External Integrations

- **Open-Meteo:** Weather information.
- **Air-quality data provider:** Environmental air-quality information.
- **Telegram Bot API:** Individual check-ins and caretaker notifications.

---

## 🔄 Check-in Workflow

A typical automated check-in follows this sequence:

**Step 1 — Environmental assessment**

EventBridge triggers the ingestion Lambda, which retrieves environmental data and evaluates the registered individual's risk.

**Step 2 — Check-in decision**

The deterministic risk engine determines whether a check-in should be initiated. The automated path considers risk level and the configured cooldown period.

**Step 3 — Workflow initiation**

AWS Step Functions starts the check-in workflow. A per-person lock helps prevent duplicate active check-ins.

**Step 4 — Message generation and delivery**

The composition component prepares the message, and the notification Lambda sends it through Telegram.

**Step 5 — Waiting for a response**

Step Functions uses a callback task token to wait for the individual's response.

**Step 6 — Response handling**

The Telegram webhook processes the response and resumes the corresponding workflow.

**Step 7 — Escalation**

If help is requested, the timeout expires, or message delivery fails, the notification component handles the appropriate escalation path.

---

## 🔐 Reliability and Engineering Considerations

Thand Saathi is designed with several safeguards for an event-driven safety application.

- **Deterministic risk decisions:** Environmental risk classification does not depend on LLM-generated reasoning.
- **Workflow orchestration:** Step Functions manages asynchronous check-ins and response timeouts.
- **Duplicate prevention:** Per-person check-in locks help prevent overlapping active workflows.
- **Controlled lock release:** A workflow can release its own lock without accidentally removing a newer workflow's lock.
- **Data freshness awareness:** Stale environmental observations can be identified by the risk engine.
- **AI fallback:** Message composition can fall back to predefined templates.
- **Event history:** Important actions and check-in outcomes are recorded for tracking and debugging.
- **Failure handling:** Workflow failure paths account for unsuccessful check-in delivery and missing responses.

---

## 🧰 Technology Stack

| Layer | Technologies |
|---|---|
| Language | Python |
| Backend | AWS Lambda |
| Infrastructure | AWS SAM, CloudFormation |
| Workflow orchestration | AWS Step Functions |
| Scheduling | Amazon EventBridge |
| Database | Amazon DynamoDB |
| Generative AI | Amazon Bedrock |
| Messaging | Telegram Bot API |
| Weather | Open-Meteo |
| Healthcare discovery | Amazon Location Service |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

---

## 🚀 Getting Started

### Prerequisites

- Python 3.12-compatible environment for the deployed Lambda runtime.
- AWS CLI configured with appropriate permissions.
- AWS SAM CLI installed.
- An AWS account with access to the required services.
- A Telegram bot created using [@BotFather](https://t.me/BotFather).

### 1. Clone the repository

```bash
git clone https://github.com/kushxlz/thand-saathi.git
cd thand-saathi
```

### 2. Create a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install development dependencies

```bash
pip install -r requirements-dev.txt
```

### 4. Run tests

```bash
pytest -q
```

### 5. Build the SAM application

```bash
sam build --template-file infrastructure/template.yaml
```

### 6. Deploy to AWS

```bash
sam deploy --guided
```

During initial deployment, configure:

- AWS Region: `ap-south-1`
- Telegram bot token
- Telegram webhook secret (at least 8 characters)
- Telegram bot username
- Bedrock model ID (can initially be left empty to use the fallback message path)

Keep credentials private. Do not commit tokens, secrets or environment-specific credentials to GitHub.

### 7. Configure the Telegram webhook

After deployment, use the API URL and webhook configuration instructions provided by the deployment outputs.

```bash
bash infrastructure/scripts/set_webhook.sh \
  <BOT_TOKEN> \
  <WEBHOOK_URL> \
  <WEBHOOK_SECRET>
```

### 8. Configure the frontend

Set the deployed API Gateway URL in:

```text
frontend/config.js
```

Then open:

```text
frontend/index.html
```

### 9. Run a demonstration

1. Register an individual through the dashboard.
2. Open the generated Telegram link for the individual.
3. Open the caretaker Telegram link.
4. Complete the Telegram linking process.
5. Initiate a manual check-in or use the simulation functionality.
6. Test the positive confirmation and help-request paths.
7. Verify timeout and escalation behaviour.

---

## 🧪 Testing

The project includes automated unit tests covering core application behaviour.

Run the complete test suite:

```bash
pytest -q
```

Current verified test result:

```text
18 passed
```

The tests include coverage for:

- Risk assessment logic.
- Environmental data processing.
- Hospital discovery behaviour.
- Check-in lock acquisition.
- Duplicate active check-in prevention.
- Expired lock reacquisition.
- Workflow-specific lock release.

---

## ⚠️ Current Limitations

Thand Saathi is currently an MVP and should be treated as a safety-support prototype.

- **API authentication:** The dashboard API does not yet implement a full user authentication and authorization layer.
- **Credential management:** Production deployments should use a dedicated secrets-management solution rather than relying solely on deployment parameters.
- **Notification delivery:** Telegram delivery depends on network connectivity and Telegram service availability.
- **Healthcare integration:** Hospital discovery does not verify real-time bed availability, medical capabilities or emergency response readiness.
- **Risk assessment:** The deterministic risk model is a prototype and requires broader validation before real-world deployment.
- **Emergency response:** The system notifies caregivers; it does not replace emergency services or professional medical care.
- **Scalability validation:** Production-scale reliability, monitoring and operational testing remain future work.

Use test data for demonstrations. Do not rely on the application as the sole mechanism for protecting a vulnerable individual.

---

## 🔭 Future Scope

Potential extensions include:

- Integration with wearable devices and temperature sensors.
- Additional environmental indicators and improved cold-wave forecasting.
- More sophisticated individual vulnerability profiles.
- Multilingual conversational check-ins.
- Cognito-based authentication and caregiver access management.
- Richer notification channels, including SMS and voice calls.
- Historical cold-wave replay and evaluation to measure risk detection behaviour.
- More comprehensive monitoring, audit trails and operational dashboards.
- An optional Strands-based agent for controlled caregiver assistance using explicitly allowlisted tools.

---

## 🎯 Project Vision

Thand Saathi is built around a simple belief:

**Technology should help people care for one another, especially when distance makes that difficult.**

By combining environmental intelligence, reliable workflow orchestration and accessible communication, Thand Saathi aims to turn passive weather monitoring into proactive human care.

A safer winter should not depend on someone remembering to make a phone call.

It should be possible to check in, notice risk and reach out when it matters.

---

**Built with ❤️ for Winter Hacks 2026.**
