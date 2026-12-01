# Player identity privacy checklist

The backend verifies PlayFab control and issues a short-lived, server-bound JWT.
It does not request EOS/storefront tokens or retain account pins or issued JWTs.
Pending challenges, rate limits and server registrations are bounded and
process-local. The independent verifier's own session remains a service secret.

Before deployment:

- Document purpose, lawful basis and access to PlayFab IDs, IPs and server logs.
- Do not log request bodies, proof secrets, sessions or JWTs.
- Set log retention and provide applicable access/erasure procedures.
- Protect and rotate signing keys and the independent verifier session.
- Retire any old pin databases, backups and HMAC keys under the deployment's
  retention policy; the application does not delete them automatically.
- Assess PlayFab provider terms and deployment-specific requirements.

Removing persistent pins reduces collected data; it does not establish legal
compliance or remove obligations for logs and other identifying information.
