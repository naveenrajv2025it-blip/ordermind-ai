import { defineRailway, project, service } from "railway/iac";
// This repository manages only its own resources in the environment. Other
// repositories export their own partial name.
// See https://docs.railway.com/infrastructure-as-code#multi-repo-projects
export const partial = "ordermind-api";
export default defineRailway(() => {
  const ordermindApi = service("ordermind-api", {
    build: { buildEnvironment: "V3", builder: "DOCKERFILE", dockerfilePath: "Dockerfile" },
    healthcheck: "/health",
    healthcheckTimeout: 120,
    replicas: { "ams": 1 },
  });

  return project("ordermind-ai", {
    variables: { managed: false },
    resources: [ordermindApi],
  });
});
