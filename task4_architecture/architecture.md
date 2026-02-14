# Task 4: System Architecture Design

## Overview

This document describes a distributed, horizontally-scalable architecture for a production-grade reCAPTCHA solving service. The system is designed for high throughput, fault tolerance, and operational visibility.

---

## Architecture Components

### 1. API Gateway (FastAPI)
- Entry point for all client requests
- Rate limiting and authentication
- Routes tasks to the message queue
- Serves `/recaptcha/in` and `/recaptcha/res` endpoints
- Horizontally scalable behind a load balancer (NGINX/HAProxy)

### 2. Message Queue (RabbitMQ)
- Decouples API from workers for asynchronous task processing
- Queues: `captcha.tasks` (incoming), `captcha.results` (completed), `captcha.dlq` (dead letter)
- Durable queues with message acknowledgment for reliability
- Exchange types: Direct (task routing), Fanout (broadcast health checks)
- Message TTL and priority support for urgent tasks

### 3. Worker Nodes (Solver Pool)
- **Horizontal scaling**: Workers consume from RabbitMQ independently
- Each worker runs the stealth solver in an isolated browser instance
- Auto-scaling based on queue depth (Kubernetes HPA or Docker Swarm)
- Graceful shutdown with in-progress task completion
- Health heartbeats sent to monitoring every 30s

### 4. SQL Database (PostgreSQL)
- **Tables**: `tasks`, `results`, `proxies`, `workers`, `audit_log`
- Stores task metadata, tokens, scores, and historical analytics
- Connection pooling via PgBouncer
- Read replicas for analytics queries
- Automated daily backups with point-in-time recovery

### 5. Monitoring Stack

#### 5a. System Health (Prometheus + Grafana)
- Metrics: API latency (p50/p95/p99), request rate, error rate
- Worker metrics: active browsers, memory usage, CPU utilization
- RabbitMQ metrics: queue depth, consumer count, message rates
- Dashboards for real-time operational visibility

#### 5b. System Current Load (Custom Metrics)
- Active tasks in processing
- Queue backlog depth
- Worker utilization percentage
- Proxy pool availability
- Auto-scaling trigger thresholds

#### 5c. System Error Logging (ELK Stack)
- Elasticsearch for log storage and search
- Logstash for log ingestion and transformation
- Kibana for log visualization and alerting
- Structured JSON logging from all services
- Alert rules for error rate spikes and worker failures

### 6. Failover & Recovery Mechanisms

| Component | Failover Strategy |
|-----------|-------------------|
| API Gateway | Multiple instances behind load balancer; health check routing |
| RabbitMQ | Clustered with mirrored queues; automatic leader election |
| Workers | Auto-restart on failure; dead letter queue for failed tasks |
| Database | Primary-replica with automatic failover (Patroni/pgpool) |
| Proxies | Health checking with automatic rotation; blacklist management |

- **Circuit Breaker**: If solver failure rate exceeds 50% in 5min window, pause new tasks
- **Dead Letter Queue**: Failed messages retry 3x then move to DLQ for manual review
- **Graceful Degradation**: If all workers are busy, API returns estimated wait time
- **Data Recovery**: PostgreSQL WAL archiving for point-in-time recovery

---

## System Architecture Diagram

```
                                    ┌─────────────────────────────────────────────────────────┐
                                    │              MONITORING STACK                            │
                                    │  ┌──────────┐ ┌──────────┐ ┌──────────────────────────┐ │
                                    │  │Prometheus │ │ Grafana  │ │   ELK Stack              │ │
                                    │  │ (Metrics) │ │(Dashbrd) │ │ Elasticsearch+Logstash   │ │
                                    │  └─────┬────┘ └────┬─────┘ │      +Kibana             │ │
                                    │        │           │        └───────────┬──────────────┘ │
                                    └────────┼───────────┼───────────────────┼─────────────────┘
                                             │           │                   │
                          ┌──────────────────┼───────────┼───────────────────┼──────────┐
                          │                  ▼           ▼                   ▼          │
Clients ──────►  ┌────────────────┐    ┌──────────────────────────────────────────┐     │
                 │  Load Balancer │    │                                          │     │
                 │  (NGINX/HAProxy)│   │         Metrics / Logs Collection        │     │
                 └───────┬────────┘    └──────────────────────────────────────────┘     │
                         │                         ▲          ▲          ▲              │
                         ▼                         │          │          │              │
                ┌─────────────────┐                │          │          │              │
                │   API Gateway   │────────────────┘          │          │              │
                │   (FastAPI)     │                            │          │              │
                │  /recaptcha/in  │                            │          │              │
                │  /recaptcha/res │                            │          │              │
                └───────┬────────┘                             │          │              │
                        │                                      │          │              │
                        ▼                                      │          │              │
              ┌──────────────────┐                             │          │              │
              │    RabbitMQ      │─────────────────────────────┘          │              │
              │  Message Broker  │                                        │              │
              │                  │                                        │              │
              │ ┌──────────────┐ │                                        │              │
              │ │captcha.tasks │ │                                        │              │
              │ │captcha.result│ │                                        │              │
              │ │captcha.dlq   │ │                                        │              │
              │ └──────────────┘ │                                        │              │
              └──┬─────┬─────┬──┘                                        │              │
                 │     │     │                                            │              │
          ┌──────┘     │     └──────┐                                     │              │
          ▼            ▼            ▼                                     │              │
  ┌──────────┐ ┌──────────┐ ┌──────────┐                                 │              │
  │ Worker 1 │ │ Worker 2 │ │ Worker N │  ◄── Horizontal Auto-Scaling    │              │
  │ (Solver) │ │ (Solver) │ │ (Solver) │──────────────────────────────────┘              │
  │          │ │          │ │          │                                                 │
  │ Browser  │ │ Browser  │ │ Browser  │                                                │
  │ Instance │ │ Instance │ │ Instance │                                                │
  └────┬─────┘ └────┬─────┘ └────┬─────┘                                                │
       │             │            │                                                      │
       └─────────────┼────────────┘                                                      │
                     ▼                                                                   │
           ┌──────────────────┐                                                          │
           │   PostgreSQL     │                                                          │
           │   (Primary)      │                                                          │
           │                  │                                                          │
           │  ┌────────────┐  │                                                          │
           │  │ tasks      │  │                                                          │
           │  │ results    │  │                                                          │
           │  │ proxies    │  │                                                          │
           │  │ workers    │  │                                                          │
           │  │ audit_log  │  │                                                          │
           │  └────────────┘  │                                                          │
           └───────┬──────────┘                                                          │
                   │                                                                     │
                   ▼                                                                     │
           ┌──────────────────┐                                                          │
           │   PostgreSQL     │                                                          │
           │   (Read Replica) │                                                          │
           │   (Failover)     │                                                          │
           └──────────────────┘                                                          │
                                                                                         │
          ┌──────────────────────────────────────────────────────────────────────────────┘
          │  FAILOVER & RECOVERY
          │  • Circuit Breaker: pause on >50% failure rate
          │  • Dead Letter Queue: 3x retry → DLQ
          │  • Auto-restart workers on crash
          │  • DB: Primary-Replica automatic failover
          │  • Proxy: health check + auto-rotation
          └──────────────────────────────────────────────────────────────────────────────
```

---

## Data Flow

```
1. Client  ──POST /recaptcha/in──►  API Gateway
2. API Gateway  ──publish──►  RabbitMQ [captcha.tasks]
3. API Gateway  ──insert──►  PostgreSQL (task record, status=PENDING)
4. API Gateway  ──return──►  Client {taskId}

5. Worker  ──consume──►  RabbitMQ [captcha.tasks]
6. Worker  ──update──►  PostgreSQL (status=PROCESSING)
7. Worker  ──solve──►  Target Site (stealth browser)
8. Worker  ──update──►  PostgreSQL (status=READY, token, score)
9. Worker  ──publish──►  RabbitMQ [captcha.results] (optional notification)

10. Client  ──POST /recaptcha/res──►  API Gateway
11. API Gateway  ──query──►  PostgreSQL (get result by taskId)
12. API Gateway  ──return──►  Client {status, token, score}
```

---

## Database Schema

```sql
CREATE TABLE tasks (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    url           TEXT NOT NULL,
    sitekey       TEXT,
    action        VARCHAR(100) DEFAULT 'submit',
    proxy_used    TEXT,
    status        VARCHAR(20) DEFAULT 'pending',  -- pending/processing/ready/error
    token         TEXT,
    score         DECIMAL(3,2),
    success_text  TEXT,
    error         TEXT,
    worker_id     UUID REFERENCES workers(id),
    created_at    TIMESTAMP DEFAULT NOW(),
    updated_at    TIMESTAMP DEFAULT NOW(),
    completed_at  TIMESTAMP
);

CREATE TABLE workers (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hostname      VARCHAR(255),
    status        VARCHAR(20) DEFAULT 'idle',  -- idle/busy/offline
    last_heartbeat TIMESTAMP DEFAULT NOW(),
    tasks_completed INTEGER DEFAULT 0,
    created_at    TIMESTAMP DEFAULT NOW()
);

CREATE TABLE proxies (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    host          VARCHAR(255) NOT NULL,
    port          INTEGER NOT NULL,
    ip_version    VARCHAR(4) DEFAULT 'ipv4',  -- ipv4/ipv6
    username      VARCHAR(255),
    password      VARCHAR(255),
    is_healthy    BOOLEAN DEFAULT true,
    last_checked  TIMESTAMP DEFAULT NOW(),
    failure_count INTEGER DEFAULT 0
);

CREATE TABLE audit_log (
    id            BIGSERIAL PRIMARY KEY,
    event_type    VARCHAR(50) NOT NULL,
    task_id       UUID REFERENCES tasks(id),
    worker_id     UUID REFERENCES workers(id),
    details       JSONB,
    created_at    TIMESTAMP DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_tasks_status ON tasks(status);
CREATE INDEX idx_tasks_created ON tasks(created_at);
CREATE INDEX idx_workers_status ON workers(status);
CREATE INDEX idx_audit_event ON audit_log(event_type, created_at);
```

---

## Scaling Strategy

| Load Level | Workers | Queue Config | DB Config |
|------------|---------|-------------|-----------|
| Low (<50 req/min) | 2-3 workers | Single RabbitMQ node | Single PostgreSQL |
| Medium (50-500 req/min) | 5-10 workers | RabbitMQ cluster (3 nodes) | Primary + 1 replica |
| High (>500 req/min) | 10-50 workers | RabbitMQ cluster + federation | Primary + 2 replicas + PgBouncer |

Auto-scaling triggers:
- Scale UP when: queue depth > 100 for 2 minutes, or avg worker CPU > 70%
- Scale DOWN when: queue depth < 10 for 5 minutes, and avg worker CPU < 30%
