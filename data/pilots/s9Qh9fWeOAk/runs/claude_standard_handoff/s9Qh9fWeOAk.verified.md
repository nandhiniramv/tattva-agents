# System Design was HARD until I Learned these 30 Concepts

**Channel:** Ashish Pratap Singh | **Source:** [YouTube](https://www.youtube.com/watch?v=s9Qh9fWeOAk) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 95.2% | **Attribution Accuracy:** 100.0% | **Unsupported Claims:** 0.0%

## Summary

The video walks through core system design concepts, starting with web fundamentals (client-server architecture, IP addresses/DNS, proxies, HTTP and APIs). It then covers scaling application servers and databases (load balancing, replication, caching) and distributed-systems topics (CAP theorem, blob storage, CDNs, microservices). It finishes with message queues, rate limiting, API gateways, and idempotency.

[⚠️ Needs Verification: Most of the summary is grounded, but CDNs are not in the evidence, and microservices are only mentioned in passing rather than covered as a standalone topic.]

## Key Ideas

- **Client-server architecture**: Most web apps have a client send requests to an always-running server, which processes them and returns a response. ([00:25](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=25s))
- **IP addresses and DNS**: Clients find servers by IP address, and DNS maps human-friendly domain names to those addresses. ([00:55](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=55s), [01:26](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=86s))
- **Proxy vs. reverse proxy**: A proxy sits in front of the client and hides its IP, while a reverse proxy intercepts client requests and forwards them to backend servers by predefined rules. ([01:55](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=115s), [02:24](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=144s))
- **REST and GraphQL APIs**: REST is stateless, resource-oriented, and uses standard HTTP methods, while GraphQL lets clients fetch exactly the fields they need. ([05:03](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=303s), [05:38](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=338s))
- **SQL vs NoSQL**: SQL databases use a strict predefined schema and follow ACID properties (transcribed as "ACIT"), making them suited to strong consistency, while NoSQL databases are designed for high scalability and don't require a fixed schema; many modern applications use both SQL and NoSQL together. ([06:40](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=400s), [07:15](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=435s))
- **Horizontal scaling with load balancers**: Load is spread across multiple servers, with a load balancer routing requests via round robin, least connections, or IP hashing and redirecting traffic on failure. ([08:19](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=499s), [08:50](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=530s))
- **Indexing trade-off**: Indexes speed reads through lookup tables but slow writes, so only frequently accessed columns should be indexed. ([09:22](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=562s), [09:51](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=591s))
- **Replication, sharding, and partitioning**: Replication uses a primary database for writes and read replicas for reads, and a read replica can take over as primary if it fails. Sharding distributes data across servers based on a sharding key (e.g., user ID) and splits data by rows, while vertical partitioning splits the database by columns. ([10:24](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=624s), [11:26](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=686s))
- **Cache-aside with TTL**: The app checks the cache first, falls back to the database on a miss and stores the result, using a TTL to avoid stale data. ([12:33](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=753s), [13:00](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=780s))
- **Blob storage and CDNs**: Blob storage like Amazon S3 holds large unstructured files, while CDNs serve content from the location closest to the user to cut load times. ([14:39](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=879s), [15:11](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=911s))
- **WebSockets vs polling**: WebSockets keep a persistent two-way connection so servers can push updates, avoiding the load and wasted bandwidth of frequent HTTP polling. ([16:14](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=974s), [16:50](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=1010s))
- **Microservices, queues, gateways, and idempotency**: Microservices communicate using APIs or message queues, and queues enable asynchronous communication. An API gateway is a centralized service that acts as a single entry point for all client requests and handles concerns like authentication, rate limiting, and logging. Idempotency ensures repeated requests produce the same result as if the request was made only once. ([19:34](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=1174s), [17:54](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=1074s))

## Attributed Claims

- Latency is the round-trip delay caused largely by physical distance, and it can be reduced by deploying across multiple data centers worldwide so users connect to the nearest one. ([02:24](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=144s), [02:52](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=172s))
- HTTP sends data in plain text, so HTTPS encrypts it using SSL/TLS. ([03:24](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=204s))
- GraphQL, introduced by Facebook in 2015, requires more server-side processing and is harder to cache than REST. ([05:38](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=338s))
- Vertical scaling hits a maximum capacity, becomes exponentially more expensive, and leaves a single point of failure. ([07:47](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=467s))
- Denormalization combines related data into one table to avoid joins and speed reads, at the cost of more storage and more complex updates. ([13:00](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=780s), [13:33](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=813s))
- Under the CAP theorem, a distributed system cannot achieve consistency, availability, and partition tolerance at once, so because network failures are inevitable one must pick consistency or availability. ([14:04](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=844s))
- Rate limiting assigns each user or IP address a request quota (e.g., 100 requests per minute); if they exceed it, the server temporarily blocks additional requests and returns an error. ([19:03](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=1143s))
- Popular rate limiting algorithms include fixed window, sliding window, and token bucket. ([19:03](https://www.youtube.com/watch?v=s9Qh9fWeOAk&t=1143s))

---

## Provenance & Evaluation

- **Video ID:** `s9Qh9fWeOAk`
- **Transcript SHA-256:** `d477c8a77841f60d9ca9b66046aac1d73f7b8cd773b73068002878c58d26fd6f`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-04T05:54:22.923653+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.0`)
- **Supported Items:** 20/21 (partial=1, unsupported=0)
- **Valid Citations:** 33/33
