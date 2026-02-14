"""
System Architecture Diagram Generator
Generates a visual architecture diagram using the 'diagrams' library.
Fallback: generates a Mermaid diagram file if 'diagrams' is not available.
"""

import os
import sys

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


def generate_with_diagrams():
    """Generate architecture diagram using the diagrams library."""
    try:
        from diagrams import Diagram, Cluster, Edge
        from diagrams.onprem.queue import RabbitMQ
        from diagrams.onprem.database import PostgreSQL
        from diagrams.onprem.monitoring import Prometheus, Grafana
        from diagrams.onprem.logging import Logstash
        from diagrams.elastic.elasticsearch import Elasticsearch, Kibana
        from diagrams.onprem.network import Nginx
        from diagrams.onprem.compute import Server
        from diagrams.programming.framework import FastAPI
        from diagrams.generic.blank import Blank
    except ImportError:
        print("[!] 'diagrams' library not installed. Generating Mermaid diagram instead.")
        return False

    output_path = os.path.join(OUTPUT_DIR, "system_architecture")

    with Diagram(
        "reCAPTCHA Solving Service Architecture",
        filename=output_path,
        show=False,
        direction="TB",
        outformat="png",
    ):
        # Client
        client = Server("Clients")

        # Load Balancer
        lb = Nginx("Load Balancer\n(NGINX)")

        client >> Edge(label="HTTPS") >> lb

        # API Layer
        with Cluster("API Layer"):
            api1 = FastAPI("API Instance 1")
            api2 = FastAPI("API Instance 2")

        lb >> api1
        lb >> api2

        # Message Queue
        with Cluster("Message Queue"):
            rabbitmq = RabbitMQ("RabbitMQ\nCluster")

        api1 >> Edge(label="publish task") >> rabbitmq
        api2 >> Edge(label="publish task") >> rabbitmq

        # Worker Pool
        with Cluster("Worker Pool (Auto-Scaling)"):
            worker1 = Server("Worker 1\n(Solver)")
            worker2 = Server("Worker 2\n(Solver)")
            worker3 = Server("Worker N\n(Solver)")

        rabbitmq >> Edge(label="consume") >> worker1
        rabbitmq >> worker2
        rabbitmq >> worker3

        # Database
        with Cluster("Database Layer"):
            db_primary = PostgreSQL("PostgreSQL\nPrimary")
            db_replica = PostgreSQL("PostgreSQL\nReplica")

        db_primary >> Edge(label="replication", style="dashed") >> db_replica

        worker1 >> Edge(label="store results") >> db_primary
        worker2 >> db_primary
        worker3 >> db_primary
        api1 >> Edge(label="query results") >> db_replica
        api2 >> db_replica

        # Monitoring
        with Cluster("Monitoring Stack"):
            prometheus = Prometheus("Prometheus\n(Metrics)")
            grafana = Grafana("Grafana\n(Dashboards)")
            es = Elasticsearch("Elasticsearch")
            logstash = Logstash("Logstash")
            kibana = Kibana("Kibana\n(Logs)")

        prometheus >> grafana
        logstash >> es >> kibana

        # Connections to monitoring
        api1 >> Edge(label="metrics", style="dashed") >> prometheus
        worker1 >> Edge(label="metrics", style="dashed") >> prometheus
        rabbitmq >> Edge(label="metrics", style="dashed") >> prometheus
        api1 >> Edge(label="logs", style="dashed") >> logstash
        worker1 >> Edge(label="logs", style="dashed") >> logstash

    print(f"[+] Diagram saved to {output_path}.png")
    return True


def generate_mermaid():
    """Generate a Mermaid diagram file as fallback."""
    mermaid_content = """graph TB
    subgraph Clients
        C[Client Applications]
    end

    subgraph "Load Balancer"
        LB[NGINX / HAProxy]
    end

    subgraph "API Layer"
        API1[FastAPI Instance 1]
        API2[FastAPI Instance 2]
    end

    subgraph "Message Queue"
        RMQ[RabbitMQ Cluster]
        Q1[captcha.tasks]
        Q2[captcha.results]
        Q3[captcha.dlq]
        RMQ --- Q1
        RMQ --- Q2
        RMQ --- Q3
    end

    subgraph "Worker Pool - Auto Scaling"
        W1[Worker 1<br/>Stealth Solver]
        W2[Worker 2<br/>Stealth Solver]
        WN[Worker N<br/>Stealth Solver]
    end

    subgraph "Database Layer"
        PG1[(PostgreSQL<br/>Primary)]
        PG2[(PostgreSQL<br/>Replica)]
        PG1 -->|replication| PG2
    end

    subgraph "Monitoring Stack"
        subgraph "System Health"
            PROM[Prometheus]
            GRAF[Grafana Dashboards]
            PROM --> GRAF
        end
        subgraph "System Load"
            LOAD[Custom Metrics<br/>Queue Depth / Worker CPU<br/>Active Tasks]
        end
        subgraph "Error Logging"
            LS[Logstash]
            ES[Elasticsearch]
            KIB[Kibana]
            LS --> ES --> KIB
        end
    end

    subgraph "Failover & Recovery"
        CB[Circuit Breaker<br/>50% failure threshold]
        DLQ[Dead Letter Queue<br/>3x retry]
        AR[Auto-Restart<br/>Worker Recovery]
        DBF[DB Failover<br/>Patroni/pgpool]
    end

    C -->|HTTPS| LB
    LB --> API1
    LB --> API2
    API1 -->|publish task| RMQ
    API2 -->|publish task| RMQ
    RMQ -->|consume| W1
    RMQ -->|consume| W2
    RMQ -->|consume| WN
    W1 -->|store results| PG1
    W2 -->|store results| PG1
    WN -->|store results| PG1
    API1 -->|query results| PG2
    API2 -->|query results| PG2
    API1 -.->|metrics| PROM
    W1 -.->|metrics| PROM
    RMQ -.->|metrics| PROM
    API1 -.->|logs| LS
    W1 -.->|logs| LS
    W1 -.->|load data| LOAD
    Q3 -.-> DLQ

    style RMQ fill:#FF6600,color:white
    style PG1 fill:#336791,color:white
    style PG2 fill:#336791,color:white
    style PROM fill:#E6522C,color:white
    style GRAF fill:#F46800,color:white
    style ES fill:#005571,color:white
    style KIB fill:#005571,color:white
"""

    mermaid_path = os.path.join(OUTPUT_DIR, "system_architecture.mmd")
    with open(mermaid_path, "w", encoding="utf-8") as f:
        f.write(mermaid_content)
    print(f"[+] Mermaid diagram saved to {mermaid_path}")
    print("    View it at https://mermaid.live or in any Markdown renderer that supports Mermaid.")
    return True


if __name__ == "__main__":
    print("Generating System Architecture Diagram...")
    if not generate_with_diagrams():
        generate_mermaid()
