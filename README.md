# 🧠 Multi-Agent Travel Assistant – Allout Engineering Assignment

A production-minded multi-agent travel assistant system built using [**Google ADK**](https://google.github.io/adk-docs/), designed to handle Dubai activity bookings, information requests, and human escalation workflows.

---

# 📌 Overview

This project implements a structured **multi-agent architecture** where a Root Orchestrator coordinates specialized agents:

- 🏝 Activity Booking Agent  
- ℹ️ Information Agent  
- 👤 Human-in-the-Loop (Escalation) Agent  

The system supports:

- Activity discovery with variations
- Pricing and policy retrieval
- Image rendering in chat
- Booking creation and persistence
- Escalation via email when unavailable
- Supervisor reply injection back into chat
- Conversation interruption handling
- Context memory per conversation

---

# 🏗 Architecture

## High-Level Architecture

```
React (Vite Frontend)
        │
FastAPI Backend API
        │
Conversation Handler (Aggregation + Context)
        │
Google ADK Multi-Agent Core
        │
Tools Layer (Database + Email + Escalation)
```

---

## 🗂 Agent & Tools Architecture Diagram

![Agents & Tools Diagram](./docs/agent_and_tools_diagram.png)


---

# 🧠 Multi-Agent Design

## 1️⃣ Root Orchestrator Agent

- Owns global conversation policy
- Routes requests to specialist agents
- Maintains tone consistency
- Applies guardrails and clarification logic

## 2️⃣ Activity Booking Agent

Responsible for:

- Querying activities
- Handling variations & pricing
- Creating bookings
- Escalating unavailable requests

Tools used:

- `search_activities`
- `quote_price`
- `create_booking`
- `create_escalation`
- `send_email`

## 3️⃣ Information Agent

Responsible for:

- Providing activity images
- Sharing cancellation & reschedule policies
- Listing variations and pricing

Returns structured payload:

```json
{
  "text": "...",
  "images": ["url1", "url2"]
}
```

## 4️⃣ Human-in-the-Loop Agent

- Creates escalation tickets
- Sends supervisor email notifications
- Handles inbound webhook replies
- Injects supervisor responses into conversation

---

# 🧩 Conversation Handler

Infrastructure layer responsible for:

- Aggregating rapid user messages (debounce window)
- Generating a single logical turn
- Ensuring idempotency via `turn_id`
- Maintaining conversation ordering
- Persisting context state

---

# 🗄 Database

SQLite database using SQLAlchemy ORM.

Main tables:

- activities
- activity_variations
- activity_images
- activity_policies
- conversations
- conversation_events
- conversation_memory
- bookings
- escalations
- supervisor_replies

## 🗄 Mock Database ER Diagram

![Database ER Diagram](./docs/allout_mock_database.png)

Initialize and seed the database:

```bash
python -m database.seed
```

---

# 🛠 Tech Stack

## Backend

- Python 3.9+
- FastAPI
- Google ADK
- Gemini 2.5 Flash (Google AI Studio)
- SQLite
- SQLAlchemy
- Pydantic
- SendGrid
- SSE (Server-Sent Events)

## Frontend

- React
- Vite
- WhatsApp-themed chat UI
- SSE client

## Infrastructure

- ngrok (webhook exposure)
- Environment variables (.env)
- .env.example provided

---

# ⚙️ Setup

## 1️⃣ Clone Repository

```bash
git clone https://github.com/KenanShahrour/multi-agent-travel-assistant.git
cd multi-agent-travel-assistant
```

## 2️⃣ Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # macOS/Linux
venv\Scripts\activate     # Windows
```

## 3️⃣ Install Backend Dependencies

```bash
pip install -r requirements.txt
```

## 4️⃣ Configure Environment Variables

```bash
cp .env.example .env
```

Fill in:

- Gemini API key
- SendGrid API key
- Supervisor email

## 5️⃣ Initialize Database

```bash
python -m database.seed
```

---

# 🚀 Running the Application

You need **four services running simultaneously**.

## 🔹 Backend

```bash
python -m uvicorn backend.server:app --host 127.0.0.1 --port 8000 --reload
```

## 🔹 Frontend

```bash
npm install
npm run dev
```

## 🔹 ADK API Server

```bash
adk api_server . --port 8001
```

## 🔹 ngrok (Email Webhook)

```bash
ngrok http 8000
```

Use the generated public URL in your SendGrid webhook configuration.

---

# ✨ Features

- Multi-agent orchestration via Google ADK
- Structured tool-based agent design
- WhatsApp-themed responsive UI
- Image rendering support
- Real-time streaming (SSE)
- Escalation flow with ticket tracking
- Supervisor reply injection
- Conversation memory
- Message interruption handling
- Clean modular architecture

---

# 📸 Results & Screenshots

## Booking Flow

![Booking Screenshot](./docs/booking-example.png)

## Information Flow

![Information Screenshot](./docs/info-example.png)

## Escalation Flow

![Escalation Screenshot](./docs/escalation-example.png)

---