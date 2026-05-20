# System Architecture

The architecture of Sahulat is highly modular, split between decoupled client interfaces and a robust FastAPI backend coordinating our multi-agent framework.

## High-Level Architecture Diagram

```mermaid
graph TD
    %% Client Layer
    subclass1[Flutter Mobile App]
    subclass2[WhatsApp Sandbox Webhook]
    
    %% API Gateway
    subclass1 -->|JSON Request| API[FastAPI / Cloud Run]
    subclass2 -->|Voice Note / Text| API
    
    %% Agents & Orchestration
    API --> Intake[Intake Agent]
    Intake -->|Parses intent| Discovery[Discovery Agent]
    Discovery -->|Fetches Mock Providers| Ranking[Ranking Agent]
    
    Ranking -->|Passes Top 3| Coordinator[Coordinator Agent]
    
    %% Parallel LLM Generation
    Coordinator -->|Simulates WhatsApp Msg| Gemini1[Gemini 2.5 Flash Persona 1]
    Coordinator -->|Simulates WhatsApp Msg| Gemini2[Gemini 2.5 Flash Persona 2]
    Coordinator -->|Simulates WhatsApp Msg| Gemini3[Gemini 2.5 Flash Persona 3]
    
    Gemini1 -->|Quotes/ETA| Booking[Booking Agent]
    Gemini2 -->|Quotes/ETA| Booking
    Gemini3 -->|Quotes/ETA| Booking
    
    Booking -->|Confirmation Msg| FollowUp[Follow-up Agent]
    
    %% Databases
    Discovery -.->|Reads `providers.json`| MockDB[(Mock Database)]
    Booking -.->|Logs to Supabase| SupabaseDB[(Supabase PostgreSQL)]
    FollowUp -.->|Updates DB Status| SupabaseDB
    
    %% Tracing Loop
    API -.->|Writes Trace Logs| SupabaseDB
```

## Component Breakdown

1. **Client Interfaces**:
   - Both Flutter and WhatsApp abstract the UI, hitting the exact same `/intake`, `/discover`, `/coordinate`, and `/book` endpoints.
2. **FastAPI Backend**:
   - The primary orchestrator handling request validation (via Pydantic) and dependency injection.
3. **Agent Core (Google-GenAI / ADK Patterns)**:
   - Contains all the sequential and parallel logic chains mapped directly to specific Gemini models optimized for speed vs reasoning.
4. **Data Sinks**:
   - `providers.json` simulates the informal economy network mapping.
   - Supabase `bookings` and `agent_traces` tables permanently log system state.
