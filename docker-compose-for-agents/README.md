<a href="https://sambanova.ai/">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/SambaNova-light-logo-1.png" height="60">
  <img alt="SambaNova logo" src="../images/SambaNova-dark-logo-1.png" height="60">
</picture>
</a>

# SambaNova Docker Compose for Agents Integration

## Overview

Docker Compose for agents is a the extension of Docker Compose's capabilities to facilitate the development, deployment, and management of AI agents and agentic applications. Docker Compose allows developers to define and run complex agent architectures, including AI models, tools, and supporting services, within the same familiar YAML syntax used for microservices.

# Multimodal agents

A multi-agent system multimodal assistance built with Google Agent Development Kit (ADK). This
project features a coordinating agent (Main) that manages one specialized sub-agent (Sambanova) for different multimodal tasks.

## Architecture

The system consists of two main agents orchestrated by Docker Compose, which plays a
**primordial role** in launching and coordinating all agent services:

### 🐙 Docker Compose Orchestration

- **Central Role**: Docker Compose serves as the foundation for the entire multi-agent system
- **Service Orchestration**: Manages the lifecycle of both agents (SambaNova and Developer)
- **Configuration Management**: Defines agent prompts, model configurations, and service dependencies
  directly in the compose file
- **Network Coordination**: Establishes secure inter-agent communication channels
- **Environment Management**: Handles API keys, model parameters, and runtime configurations

### SambaNova Components

### 🦆 Main (Main Agent)

- **Role**: SambaNova assistant and project coordinator
- **Model**: SambaNova MiniMax-M3.1-Flash
- **Provider**: SambaNova API
- **Capabilities**: Describe multimodal info and routes requests to appropriate sub-agent based on user needs

### 🧠 Developer Agent

- **Role**: Developer and problem-solving
- **Model**: Qwen3 8B (`ai/qwen3:8B-Q4_0`), run locally by Docker Model Runner
- **Specialization**: programming problem-solving scenarios

## Features

- **Multi-agent coordination**: Routing between specialized agents
- **Multimodal expertise**: One agent specializes in multimodal (text and image)
- **Coding expertise**: All agents specialize in coding
- **FastAPI web interface**: RESTful API with web interface support
- **Docker containerization**: Easy deployment with Docker Compose

## Quick Start

### Prerequisites

- **[Docker Desktop] 4.43.0+ or [Docker Engine]** installed.
- **A laptop or workstation with a GPU** (e.g., a MacBook) for running open models locally. If you
  don't have a GPU, you can alternatively use **[Docker Offload]**.
- If you're using [Docker Engine] on Linux or [Docker Desktop] on Windows, ensure that the
  [Docker Model Runner requirements] are met (specifically that GPU
  support is enabled) and the necessary drivers are installed.
- If you're using Docker Engine on Linux, ensure you have [Docker Compose] 2.38.1 or later installed.

### Configuration

1. **You need a SambaNova API Key**: <https://cloud.sambanova.ai/apis?utm_source=docker&utm_medium=external&utm_campaign=cloud_signup>
2. Copy the example file and add your key:

```bash
cp .env.example .env
```

```env
SAMBANOVA_API_KEY=<your_sambanova_api_key>
SAMBANOVA_BASE_URL=https://api.sambanova.ai/v1
SAMBANOVA_CHAT_MODEL=MiniMax-M3.1-Flash
```

Only the key is required. If you leave `SAMBANOVA_BASE_URL` or `SAMBANOVA_CHAT_MODEL` out, or empty, the values above
are used. An empty or missing key stops `docker compose` with an error before anything starts.

### ✋ All the prompts are defined in the 🐙 compose file

### Start the services

```bash
docker compose up
# if you updated the code, use --build
```

The application will be available at [http://0.0.0.0:8000](http://0.0.0.0:8000)

### Usage

The agents can be accessed through the web interface or API endpoints.

> Activate Token Streaming

**You can try this**:

Upload an app diagram image, and then type:

```text
Sambanova, describe this app
Explain the info and the stack required to develop this app
```

```text
Developer can you create a code from this description using python
```

> ✋ For a public demo, stay simple, the above examples are working.

#### Routing Requests

- **General requests**: Handled by Main, who routes to appropriate sub-agent
- **Specific agent requests**
  + "I want to speak with SambaNova" → Routes to SambaNova agent

[Docker Compose]: https://github.com/docker/compose
[Docker Desktop]: https://www.docker.com/products/docker-desktop/
[Docker Engine]: https://docs.docker.com/engine/
[Docker Model Runner requirements]: https://docs.docker.com/ai/model-runner/
[Docker Offload]: https://www.docker.com/products/docker-offload/

# Diagram

<p align="center">
  <img src="images/agent_architecture.png" alt="UML Architecture">
</p>