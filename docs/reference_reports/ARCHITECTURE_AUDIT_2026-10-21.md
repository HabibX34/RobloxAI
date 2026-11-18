ROBLOXAI — Complete Architecture & File-by-File Technical Audit
Technical architecture review | October 21, 2026

Project: ROBLOXAI
System type: Local AI development assistant with Roblox Studio integration
Primary technologies: Python, Ollama, SQLite, Luau, C++, CMake, PowerShell
Architecture reviewed: The complete directory tree supplied in your message
1. Executive Architecture Assessment
Core chat previously tested
Studio integration unverified
Repository-wide audit

Your hierarchy describes a system that is significantly more ambitious than a Roblox chatbot. ROBLOXAI is designed to become a local AI development environment capable of understanding, planning, inspecting, editing, and testing Roblox projects through Roblox Studio.

The intended architecture has six major layers.
Layer 1 — Roblox Studio Plugin

Chat interface · Script inspection · Hierarchy access · User approval

HTTP requests and structured responses

Layer 2 — Python Backend API

Request routing · Sessions · Project selection · Health


Layer 3 — Assistant Orchestration

Context · Planning · Action validation · Permission enforcement


Layer 4 — LLM Engine

Ollama / Optional C++ inference



Layer 5 — Tool Execution

Scripts · Instances · Tests · Studio output




Layer 6 — Persistence & Knowledge

SQLite · Conversations · Project memory · Documentation


This diagram represents the intended architectural relationships, not a verified claim that every connection is currently functional.
Important scope distinction
The supplied tree is a Windows filesystem repository, not a Roblox game's DataModel hierarchy.

For example, studio-plugin/src/Client/ChatController.lua does not automatically mean the script belongs under StarterPlayerScripts. Its correct runtime location depends on how the Studio plugin is packaged and what default.project.json defines.

Likewise, the Python backend under server/app/ runs outside Roblox Studio. It is not placed inside ServerScriptService.

Confusing these environments would create serious mistakes in the architecture review.
What is verified, and what is not?
For clarity, I will distinguish four evidence levels:
Classification	Meaning
Previously working	Behavior demonstrated by code or test outputs shared earlier in this project.
Partially verified	Some known functionality exists, but the complete current implementation has not been inspected.
Unverified	The supplied hierarchy proves that a file or directory is listed, but not what its contents implement.
Generated / infrastructure	IDE files, bytecode caches, test caches, and supporting filesystem structures that are not application modules.

I have the current hierarchy and previously shared backend code and tests, not the source contents of every file in this tree. Therefore, I cannot truthfully classify an uninspected module as complete, broken, or a placeholder merely from its name.

For each source file, I will document its architectural contract, interactions, edge cases, and the implementation evidence available. Missing verification will be explicitly identified rather than disguised as fact.

2. Root Files and Repository Configuration
2.1 Repository root — C:\...\RobloxAI\
Architectural role: The repository root is the integration boundary for all ROBLOXAI components. It separates configuration, server infrastructure, the native C++ engine, Studio-side Luau, development scripts, project knowledge, and automated tests.

Ideally, all subprojects should be reproducible from this root without depending on hard-coded developer-specific paths. The root also establishes relative-path conventions for config loading, databases, prompt templates, and launch commands.

Status: Repository structure supplied; overall build and integration health unverified.
.gitattributes
Purpose: Controls how Git treats files, especially line endings, text normalization, binary classification, and potentially Git LFS handling.

This matters in a mixed Windows repository containing Python, Luau, PowerShell, C++, JSON, and TOML. Consistent line-ending rules prevent unnecessary diffs and some cross-platform scripting problems.

Current status: Unverified. The file exists in the tree, but its actual attribute rules have not been supplied.

Audit requirements: Confirm that source files have predictable line endings, SQLite databases are treated as binary, and generated files are not accidentally subjected to inappropriate text filters.
.gitignore
Purpose: Prevents generated files, local credentials, machine-specific settings, temporary databases, Python caches, compiler outputs, and logs from entering version control.

It should handle the nested .pytest_cache and __pycache__ directories, CMake build directories, local .env, and sensitive .idea metadata.

Current status: Unverified.

Audit requirements: Check for exclusions covering server/.env, server/data/*.db where databases are local-only, build artifacts, caches, and sensitive project snapshots. Ensure .env.example remains trackable.
README.md
Purpose: The main developer-facing description of ROBLOXAI.

It should explain what the application does, its architecture, installation requirements, Ollama setup, backend startup, Roblox Studio plugin installation, configuration, and testing.

It is also the best entry point for contributors trying to understand how the Python, C++, and Luau components fit together.

Current status: Unverified for the current repository. A README was present in an earlier backend MVP archive, but that older file does not establish the current README's completeness.

Recommended additions: Architecture diagram, supported model profiles, environment setup, security model, approval workflow, test commands, and troubleshooting.

3. Configuration System — config/
Directory role: Centralized application configuration. This directory should hold declarative settings rather than executable application logic. Runtime components read configuration from here and validate it before using it.

Status: Partially verified. The Python configuration loader and selected TOML settings were previously shared, but the current versions of all configuration files have not been inspected.
3.1 config/models.toml
Primary goal: Define available AI model profiles independently of the application implementation.

Previously shared profiles included Ollama model identifiers, context sizes, maximum generation tokens, sampling temperatures, and other generation settings. The model configuration is essential because different models may have very different memory requirements and performance characteristics.

Interactions: server/app/core/config.py, server/app/llm/model_registry.py, server/app/llm/ollama_provider.py, and potentially cpp-engine/src/ModelConfig.cpp.

Edge cases: An unknown profile, missing local model, invalid token limits, insufficient GPU memory, or profile settings exceeding the model's real context capabilities.

Current status: Partially verified. Model profiles have previously been loaded and used with Ollama. Your current profile values may differ from the older code we reviewed.

Missing or unverified: Cross-field validation, model capability checks, consistent C++/Python interpretation, and useful diagnostics for invalid profiles.
3.2 config/settings.toml
Primary goal: Define system-wide application settings, including the HTTP server, model selection, security policy, context assembly, generation defaults, hardware preferences, and storage directories.

This should be the authoritative operational configuration for the Python application, rather than scattering those values throughout individual modules.

Interactions: core/config.py, API initialization, assistant services, storage components, and launch scripts.

Current status: Partially verified. Earlier settings were successfully read by the Python backend and CLI.

Audit concerns: Configuration precedence, path resolution, approval policy consistency, range validation, and accidental conflicts between settings.toml and models.toml.
3.3 config/prompts/
Directory role: Stores prompt templates used to define assistant behavior and specialized roles. The directory allows prompts to evolve separately from the Python service code.

Status: Unverified as a runtime-integrated system.
config/prompts/system.txt
The intended top-level instruction template for ROBLOXAI. It should define the assistant's identity, Roblox specialization, operating boundaries, approval requirements, and tool-use rules.

It should explicitly prevent the model from claiming to have modified Roblox Studio unless a verified tool result confirms the modification.

Status: Unverified. A previously shared ChatService used an inline DEFAULT_SYSTEM_PROMPT; whether this file is now loaded instead is not established.
config/prompts/builder.txt
The intended prompt for Roblox world-building and instance-construction operations. It should focus on object hierarchies, transformations, properties, asset placement, and scene organization.

It must instruct the model to propose valid structured operations rather than imagining that its natural-language response has already changed Workspace.

Status: Unverified. Its connection to InstanceEditor.lua and the action execution pipeline has not been demonstrated.
config/prompts/coder.txt
The intended specialist prompt for writing, editing, and explaining Luau code.

It should emphasize Roblox services, strict client-server responsibilities, readable modules, type annotations where appropriate, and respect for existing project architecture.

It should also distinguish full file replacement from targeted code modification.

Status: Unverified. No evidence yet that the orchestrator dynamically selects this template.
config/prompts/debugger.txt
The intended debugging prompt, responsible for reasoning from errors, stack traces, Roblox output, script context, and reproduction steps.

The ideal behavior is to identify likely causes, request relevant context, propose a testable fix, and avoid applying changes without authorization.

Status: Unverified. Integration with OutputReader.lua, TestRunner.lua, and backend debugging tools needs confirmation.
config/prompts/planner.txt
The intended planning template used to translate large development requests into ordered implementation tasks, identify prerequisites, and separate design from execution.

It should generate actionable steps with dependencies and explicit criteria for completion.

Status: Unverified. Actual usage by assistant/planner.py has not been shown.
config/prompts/reviewer.txt
The intended code-review and architecture-review template. It should inspect code correctness, maintainability, network trust boundaries, performance, race conditions, and API usage.

It should produce findings supported by actual source content, with file paths and a clear distinction between confirmed defects and suspected risks.

Status: Unverified. No demonstrated automated review workflow currently connects this file to Studio context acquisition.
3.4 config/schemas/
Directory role: Machine-readable interface contracts for model outputs and backend actions.

The most important architectural requirement is that model-generated content should not be treated as executable instructions merely because it looks plausible.

Status: Unverified.
config/schemas/action.schema.json
Defines the expected JSON structure of an action intended for execution against Roblox Studio.

An appropriate action schema should capture action type, target identity, arguments, expected side effects, and information needed for validation and approval.

The backend should validate incoming actions against a strict allowlist, not merely check JSON syntax.

Status: Unverified. The existence of a schema file does not establish that runtime validation is enforced.
config/schemas/response.schema.json
Defines the expected structure of a complete assistant response, potentially containing explanations, structured actions, warnings, and follow-up requirements.

A well-designed response schema allows the UI to render natural-language output independently from actions awaiting review.

Status: Unverified. Compatibility with server/app/schemas/chat.py and other response models needs to be checked.

4. Native Inference Engine — cpp-engine/
Directory: cpp-engine/

Architectural goal: Provide a C++ inference or orchestration layer that could eventually reduce Python-side overhead, integrate directly with llama.cpp, or expose native model functionality through a stable interface.

This is a separate component from the Roblox Studio plugin. It should run locally on the developer's computer, not inside the Roblox game environment.

A key architectural question is whether this engine is intended to replace Python inference operations, complement them, or eventually become the primary backend. Having both Python and C++ engines without an explicit ownership boundary can lead to duplicate configuration logic and inconsistent model behavior.

Directory status: Source structure present; build and runtime functionality unverified.
4.1 C++ Build Configuration
cpp-engine/CMakeLists.txt
Primary role: The CMake build definition for the native engine.

It should define the required C++ language standard, library or executable targets, public include directories, source files, platform dependencies, and test targets.

It should also determine how external model backends such as llama.cpp are linked and whether Ollama integration requires an HTTP client library.

Interactions: All files in include/ and src/, external dependencies, compiler toolchains, and any test targets.

Edge cases: Missing SDKs, unsupported compiler flags, incompatible dependency versions, or assumptions about a single operating system.

Current status: Unverified. The file exists, but a successful CMake configure/build for this project has not been demonstrated.
cpp-engine/CMakePresets.json
Primary role: Define reproducible CMake configuration and build presets.

This should allow the project to be configured consistently from CLion, a terminal, or CI without repeatedly specifying generators, build directories, and compiler settings.

Current status: Unverified.

Audit concerns: Verify that presets do not contain machine-specific absolute paths and that Debug and Release builds use appropriate settings.
cpp-engine/external/
Role: Intended storage or integration point for third-party native libraries.

Potential dependencies include an inference runtime, HTTP client, JSON library, or testing framework, but the directory listing does not establish that any particular dependency has been installed.

Current status: Empty in the supplied hierarchy.

Architectural concern: The dependency acquisition strategy is undefined from the listing alone. If dependencies are downloaded by CMake instead, an empty directory may be intentional rather than incomplete.
4.2 Public C++ Headers — cpp-engine/include/robloxai/
Directory role: Define interfaces and data structures that consumers of the native engine can depend on without accessing implementation details.

Keeping these headers separate from source files supports clean compilation boundaries and future library reuse.

Status: Interface definitions exist by filename; declarations and ABI compatibility unverified.
cpp-engine/include/robloxai/Engine.hpp
Primary role: Public interface to the native engine.

The intended Engine class would coordinate initialization, provider selection, generation requests, model shutdown, and possibly conversation-context handling.

It should represent a high-level API so callers do not need to know whether generation is performed by an Ollama HTTP backend or an embedded native runtime.

Interactions: IInferenceProvider.hpp, ModelConfig.hpp, GenerationParams.hpp, ContextManager.hpp, and src/Engine.cpp.

Important design issues: Thread ownership, synchronous versus asynchronous generation, cancellation, shutdown during active inference, error propagation, and resource cleanup.

Current status: Unverified. The existence of its corresponding implementation file does not prove these methods are implemented.
cpp-engine/include/robloxai/IInferenceProvider.hpp
Primary role: The abstraction for different inference backends.

The intended interface should standardize operations such as checking model readiness, generating text, reporting errors, and optionally streaming tokens.

It should allow Engine to communicate with inference providers without depending on their implementation details.

Interactions: Engine.cpp, LlamaCppProvider.cpp, OllamaProvider.cpp.

Current status: Unverified.

Architectural requirement: The interface must define how generation parameters, errors, cancellation, and streaming are represented. Otherwise, providers may implement incompatible behavior.
cpp-engine/include/robloxai/GenerationParams.hpp
Primary role: Define generation parameters shared by native inference providers.

Expected concepts include context length, maximum output tokens, temperature, top-p sampling, seed, and possibly stop sequences.

This structure is especially relevant to the generation-limit problem you previously investigated.

Interactions: Engine.hpp, inference providers, and model configuration.

Current status: Unverified.

Potential issue: The C++ parameters and Python generation settings must agree semantically. For example, num_ctx and num_predict are different limits and should never be treated interchangeably.
cpp-engine/include/robloxai/ModelConfig.hpp
Primary role: Represent the configuration of a particular inference model.

It should identify the model, its provider, default generation settings, and any resource or capability constraints needed by the engine.

Interactions: src/ModelConfig.cpp, Engine, and inference-provider initialization.

Current status: Unverified.

Audit concerns: Handling missing configuration values, invalid model names, provider-specific options, and consistency with the TOML model profiles.
cpp-engine/include/robloxai/ContextManager.hpp
Primary role: Define native conversation-context management.

Depending on the design, it could track turns, system instructions, selected memory, context budgets, and token consumption before generation.

Interactions: src/ContextManager.cpp, Engine, and potentially the Python assistant/context_manager.py.

Current status: Unverified.

Architectural concern: There are two components named ContextManager in different languages. The project needs a clear decision about which one owns context selection and truncation. Duplicate independent implementations can produce inconsistent answers from identical conversation histories.
4.3 Native Implementations — cpp-engine/src/
Directory role: Holds private C++ implementations of the interfaces exposed through include/robloxai/.

Status: Unverified.
cpp-engine/src/Engine.cpp
Primary role: Implement engine lifecycle and coordinate inference requests.

A correct implementation should select the configured provider, prepare a request, handle response errors, and return results through the public Engine interface.

It should also prevent provider use before initialization or after shutdown.

Current status: Unverified.

Missing evidence: No build output, native integration test, or demonstrated invocation from the Python backend has been supplied.
cpp-engine/src/ModelConfig.cpp
Primary role: Implement model-configuration behavior such as parsing, defaulting, normalization, or validation, depending on what ModelConfig.hpp declares.

Interactions: Native engine initialization and provider-specific configuration.

Current status: Unverified.

Audit concerns: Invalid values should produce explicit errors rather than silently falling back to unsafe or incompatible settings.
cpp-engine/src/ContextManager.cpp
Primary role: Implement the native context-management contract.

It should manage the order and size of messages, preserve essential instructions, and avoid exceeding the available model context window.

Current status: Unverified.

Critical distinction: Context-window management should not be confused with conversation persistence. SQLite is the durable storage layer; context management decides which information is sent to an inference model for a particular request.
4.4 Native Providers — cpp-engine/src/providers/
Directory role: Backend-specific implementations of the generic inference interface.

Status: Unverified.
cpp-engine/src/providers/LlamaCppProvider.cpp
Primary role: Integrate the native engine with a llama.cpp-compatible inference runtime.

Depending on the chosen approach, this provider could load model weights directly or communicate with a separately running llama-server process.

It needs to manage inference resources, context allocation, generation parameters, model failures, and cancellation.

Current status: Unverified.

Missing evidence: No confirmed model-loading behavior, working native generation test, or measured performance comparison.
cpp-engine/src/providers/OllamaProvider.cpp
Primary role: Implement Ollama access from C++.

This would typically communicate with an Ollama HTTP endpoint and translate between native engine request structures and Ollama's API.

Interactions: IInferenceProvider, ModelConfig, Ollama, and Engine.

Current status: Unverified.

Architectural concern: The Python backend already has an Ollama provider. The project should avoid maintaining two independent and diverging implementations unless both have clearly defined use cases and contract tests.
4.5 cpp-engine/tests/
Role: Intended location for C++ unit and integration tests.

The ideal test suite would exercise model configuration, provider selection, context limits, error handling, and engine lifecycle. Provider tests should be separable from real model-inference tests so ordinary builds do not require a running Ollama service.

Current status: Empty in the supplied hierarchy.

Assessment: Native test coverage is not evidenced here. This is a priority before integrating the C++ engine into production workflows.

5. Knowledge, Workspace, and Logs
5.1 knowledge/
Primary role: A repository of reference material that ROBLOXAI may retrieve when answering development questions.

It could support a future retrieval-augmented generation system by providing focused documentation, validated patterns, and Roblox-specific knowledge.

However, directories alone do not establish that retrieval or indexing has been implemented.

Current status: Organizational structure present; no individual knowledge files listed.
knowledge/design-patterns/
Intended to contain reusable software architecture knowledge: module boundaries, dependency management, event-driven programming, state machines, service patterns, and testing strategies.

For RobloxAI, this could help the model choose appropriate designs rather than repeatedly inventing ad hoc structures.

Status: Empty in the supplied hierarchy. No indexed content verified.
knowledge/game-design/
Intended to contain gameplay design references, progression structures, balancing concepts, multiplayer mechanics, retention systems, and game-design frameworks.

It should be treated as reference material rather than as confirmed facts about any particular user project.

Status: Empty in the supplied hierarchy.
knowledge/luau/
Intended to contain Luau language references, type-system guidance, recommended module patterns, and scripting examples.

This is important for preventing an AI model from generating ordinary Lua code that does not respect Roblox-specific APIs or execution semantics.

Status: Empty in the supplied hierarchy.
knowledge/roblox-api/
Intended to contain Roblox API references, service descriptions, class members, deprecations, and client-server API availability.

Any future indexing process must keep this material version-aware and distinguish official API facts from examples or community recommendations.

Status: Empty in the supplied hierarchy.
5.2 logs/
Primary role: Central directory for application-generated diagnostic logs.

Useful log categories would include startup events, model requests, provider errors, action proposals, approval decisions, and tool execution results.

Sensitive script contents and complete prompts should not be logged indiscriminately.

Current status: No runtime log files listed.
logs/.gitkeep
A conventional empty marker file that allows Git to retain the logs directory when no log files exist.

It has no runtime behavior and is not a logging implementation.

Status: Infrastructure marker.
5.3 projects/
Primary role: Filesystem storage area intended for project-specific working data.

This is distinct from the Python package server/app/projects/. The root projects/ directory stores data; server/app/projects/ is where project-management code belongs.

Possible future contents include snapshots, project manifests, imported Roblox hierarchy metadata, or approved working artifacts.

Current status: No stored project files listed.
projects/.gitkeep
Retains the empty projects directory in version control.

Status: Infrastructure marker.

Important: An empty filesystem projects/ directory does not contradict previously working project memory, because your existing project summaries were stored in SQLite.

6. Development and Operations — scripts/
Directory role: Centralize installation, startup, shutdown, and performance-testing commands for the Windows development environment.

These files should coordinate application lifecycle without duplicating business logic.

Status: Four PowerShell scripts present; current contents not inspected.
scripts/setup.ps1
Primary role: Prepare ROBLOXAI's development environment.

It should validate prerequisites, create the Python virtual environment where applicable, install dependencies, initialize required directories, and check availability of Ollama and other optional components.

Edge cases: Python installations on different PATH entries, missing pip, restricted PowerShell execution policy, dependency download failures, and partial setup.

Current status: Unverified.

Your earlier Windows environment had multiple Python installations, so interpreter selection should be explicit rather than assuming python always points to the intended executable.
scripts/start.ps1
Primary role: Start ROBLOXAI's local services.

It should launch the configured backend and optionally verify that Ollama is reachable. If the C++ engine becomes a required service, startup order and process supervision will need to be defined here or in a dedicated launcher.

Current status: Unverified.

Audit concerns: Duplicate server instances, stale ports, orphaned processes, unavailable models, and misleading success messages.
scripts/stop.ps1
Primary role: Stop processes started by ROBLOXAI in a controlled manner.

It should target only processes that belong to this application, avoid disrupting unrelated local Ollama clients, and release ports and resources cleanly.

Current status: Unverified.

Audit concern: A broad process-kill command could terminate unrelated development work.
scripts/benchmark-models.ps1
Primary role: Automate benchmarking of configured local language models.

A meaningful benchmark should measure generation throughput, prompt processing throughput, total latency, token counts, context-window behavior, and relevant resource usage.

Interactions: Ollama or another inference provider, model configuration, and potentially backend benchmarking services.

Current status: Unverified.

Audit requirement: Benchmarks should use comparable prompts and generation limits and report when GPU/CPU offloading differs between runs.

7. Python Backend — server/
Directory: server/

Primary architectural role: The central application runtime.

The Python backend should receive requests from the Roblox Studio plugin, assemble context, communicate with the selected language model, manage conversations and project information, validate proposed actions, coordinate tool execution, and persist state.

The most important architectural principle is that the AI model proposes; trusted application code validates and authorizes; Roblox Studio executes only approved operations.

The backend must never assume that a model-generated action is trustworthy just because it follows a JSON schema.

Current status: Core chat, Ollama inference, conversation storage, and project-memory storage were previously demonstrated. The complete HTTP API and Studio action pipeline remain unverified.
7.1 Root Backend Files
server/.env
Role: Local environment-specific configuration, potentially containing service overrides, credentials, secrets, development flags, or host-specific paths.

It should not contain general project defaults that belong in the TOML files.

Status: Present; contents deliberately uninspected.

Security requirements: Must not be committed to Git. Access should be restricted, values must not be printed in logs, and secrets should be handled through environment-aware configuration.
server/.env.example
Role: Safe template documenting required or optional environment variables.

It should contain example values and descriptions, never actual credentials.

Status: Present; completeness unverified.

Recommended content: Backend host/port overrides, Ollama endpoint, database path, and any authentication configuration needed for Studio-to-backend requests.
server/pyproject.toml
Role: Python project metadata and tool configuration.

It may control packaging, pytest discovery, linting, formatting, typing, and dependency management.

Status: Unverified.

Audit concerns: Supported Python versions, consistent pytest collection behavior, package structure, and compatibility with the Python interpreter actually used to run ROBLOXAI.
server/requirements.txt
Role: Installable Python dependency list.

Previously demonstrated functionality requires an HTTP client for Ollama and pytest for tests; the broader API architecture may require additional dependencies.

Status: File present; current dependency contents unverified.

Audit concerns: Version constraints, compatibility with recent Python releases, and divergence from dependencies declared in pyproject.toml.
server/test_chat_service.py
Primary goal: Development CLI for interacting directly with ChatService without relying on the Roblox Studio plugin.

This file is especially valuable because it separates failures in the model/chat backend from failures in Studio integration.

In the previously shared implementation, it created a configuration object, Ollama provider, SQLite-backed conversation store, project-memory store, and ChatService.

It exposed interactive commands for creating, switching, listing, clearing, and deleting conversations, selecting a project, and managing its saved memory.

Interactions: core/config.py, llm/ollama_provider.py, assistant/chat_service.py, storage/conversation_store.py, and storage/project_memory_store.py.

Current status: Previously working
 as a local development CLI.

Known functionality: Conversational requests, persisted history, project selection, manual memory replacement after confirmation, and error reporting.

Remaining concerns: The CLI is not a production Studio interface. Project selection was session-local in the previously shared version; model outputs hitting generation limits were reported as errors, and unsuccessful requests were not necessarily preserved in conversation history.

Its name also resembles a pytest file despite being a manual CLI. A clearer long-term name would be scripts/chat_cli.py.
server/test_config.py
Primary role: A development smoke-test entry point for loading and displaying or validating application configuration.

Interactions: Likely core/config.py, settings.toml, and models.toml.

Current status: Unverified.

Audit concerns: Whether it is an executable diagnostic script or a pytest-discoverable test, whether it exposes environment-sensitive values, and whether it duplicates formal configuration tests.
server/test_ollama.py
Primary role: Direct integration test or diagnostic script for the configured Ollama model.

It should establish whether Ollama is reachable, whether the selected model exists, and whether a normal generation request succeeds.

Current status: Partially verified by previous Ollama test activity; the current script contents have not been inspected.
server/test_ollama_raw.py
Primary role: Lower-level diagnostic script that exposes Ollama's raw API response rather than only the final assistant text.

This is particularly useful for diagnosing generation termination and token budgeting.

Previously shared output confirmed fields including done_reason, prompt_eval_count, eval_count, and timing information. A test returned HTTP 200 and done_reason: stop.

Current status: Previously working
 as a direct inference diagnostic.

Remaining concerns: It should distinguish normal completion, token-limit termination, transport failures, malformed responses, and internal model errors without dumping excessive diagnostic data by default.
7.2 Application Package — server/app/
Directory role: Python application package containing all runtime services and domain logic.

It should be importable independently of the current working directory.

Status: Partially operational based on previously shared source.
server/app/__init__.py
Role: Marks app as a conventional Python package and can expose package-level metadata or public imports.

Status: Present; contents unverified. No additional runtime responsibilities should be assumed.
server/app/main.py
Primary role: Expected entry point for the backend HTTP application.

Based on the surrounding API structure, its responsibilities should include creating the HTTP application, registering route modules, initializing dependencies, configuring error handlers, setting up logging, and managing service startup and shutdown.

It should be the composition root rather than a location where business logic is duplicated.

Interactions: api/routes_*.py, core/config.py, storage, model providers, and service objects.

Current status: Unverified for the current version. An earlier MVP contained an application entry point, but that does not verify current route registration.

Critical checks: Whether all API routers are registered, whether model providers close cleanly, whether application state is scoped properly, and whether malformed requests receive consistent error responses.

8. Backend HTTP API — server/app/api/
Directory role: Define the HTTP contract between the external caller and the backend.

For the Roblox Studio plugin, this layer should expose a small, explicit set of operations rather than arbitrary Python execution.

The API should not directly mutate Roblox Studio. Instead, it can accept context, return proposals, manage approval records, and coordinate requests through an authenticated Studio-side execution mechanism.

Current status: Route files exist, but the implementation and registration of each endpoint are unverified.
server/app/api/__init__.py
Role: Package initializer for the API layer.

It may expose the main router or be intentionally empty.

Status: Present; implementation unverified.
server/app/api/routes_chat.py
Primary goal: Expose chat functionality to external clients.

The expected endpoint should accept a user message, conversation identifier, selected project context, and permitted Studio context. It should invoke the assistant layer and return a structured response suitable for the plugin UI.

Interactions: ChatService, conversation storage, request/response schemas, model inference, and possibly the orchestrator.

Required edge-case handling: Empty input, unknown conversation IDs, model timeouts, output truncation, oversized context, and simultaneous messages in one session.

Current status: Unverified. Chat functionality works through the CLI, but that does not establish that the HTTP route works.
server/app/api/routes_actions.py
Primary goal: Handle structured AI actions and their approval or execution lifecycle.

It should provide controlled transitions such as proposing, validating, approving, rejecting, dispatching, and recording results.

The exact endpoint design depends on whether execution is initiated by the plugin or coordinated through a server-side pending-action queue.

Interactions: assistant/action_validator.py, services/approval_service.py, tools/registry.py, and the Studio plugin's ApprovalController.lua and BackendClient.lua.

Security requirements: Only approved actions should execute. Every approval must be bound to the exact action payload, target project/session, and current proposal version. Editing a proposal after approval must invalidate that approval.

Current status: Unverified. Presence of this file does not prove that approval enforcement is functional.
server/app/api/routes_health.py
Primary goal: Expose lightweight backend health and readiness information.

A good design distinguishes the HTTP process being alive from Ollama being reachable and the configured model being ready to generate.

Interactions: Backend application state and inference-provider health checks.

Current status: Unverified.

Audit concerns: An endpoint must not falsely report full readiness when the model is unavailable, and health checks should avoid triggering expensive inference unnecessarily.
server/app/api/routes_projects.py
Primary goal: Provide HTTP access to project selection, project metadata, and potentially project memory.

It should allow the Studio plugin to identify which Roblox project the user is working on and retrieve the appropriate associated information.

Interactions: projects/manager.py, projects/storage.py, project-memory storage, and project schemas.

Current status: Unverified.

Important design concern: A project name is not necessarily a unique project identity. Two places can share a name; persistent project identifiers are preferable.
server/app/api/routes_sessions.py
Primary goal: Manage interaction sessions.

Sessions should distinguish the currently connected Studio plugin instance, the current conversation, and the currently selected Roblox project.

Interactions: Session schema, history service, conversation store, project manager, and plugin connection handling.

Current status: Unverified.

Critical distinction: A session is not necessarily a conversation. A session represents a runtime connection or working context, whereas a conversation is a persisted sequence of messages.

9. Core Application Services — server/app/core/
Directory role: Hold shared infrastructure that is needed by many application layers but is not specific to any one Roblox feature.

The core layer should remain independent of API routes and UI implementation.
server/app/core/__init__.py
Python package initializer.

Status: Present; contents unverified.
server/app/core/config.py
Primary goal: Load and resolve ROBLOXAI configuration.

Previously shared code used Python's TOML handling, resolved the project root from the module location, and loaded application and model settings.

Interactions: TOML files, model providers, storage initialization, and application startup.

Current status: Previously working
 for the configuration paths exercised in earlier tests.

Known functionality: Selected model/profile configuration was loaded successfully by the CLI and passed into OllamaProvider.

Still unverified: Exhaustive validation, malformed-file handling, precedence between settings and environment variables, and compatibility with every configured model profile.

Recommended boundary: Configuration parsing should happen here, while model-specific validation may be delegated to the model registry.
server/app/core/exceptions.py
Primary role: Define application-specific exception types.

These could distinguish configuration errors, unavailable models, invalid project state, schema violations, authorization failures, and Studio execution errors.

A consistent exception hierarchy allows API endpoints to translate failures into predictable client responses.

Current status: Unverified.

Architectural requirement: Avoid exposing raw stack traces to the Studio UI. Preserve detailed diagnostics in trusted logs while returning safe error messages to clients.
server/app/core/logging.py
Primary role: Initialize and standardize application logging.

It should handle logger names, log levels, formatting, output destinations, and sensitive-data filtering.

Current status: Unverified.

Audit concerns: Concurrent log writes, overly verbose prompt logging, diagnostic correlation between API requests and action execution, and accidental storage of sensitive project contents.

10. Model Provider Layer — server/app/llm/
Directory role: Isolate inference technology from higher-level assistant logic.

ChatService and the orchestrator should not depend on the internal details of Ollama's HTTP request format or a particular native inference runtime.

Current status: Ollama integration previously demonstrated; other abstractions unverified.
server/app/llm/__init__.py
Python package initializer for LLM services.

Status: Present; contents unverified.
server/app/llm/base.py
Primary goal: Define a provider-independent inference interface.

It should establish how the rest of the application requests text generation and receives results, including error handling, optional streaming, and provider metadata.

Interactions: ollama_provider.py, cpp_provider.py, and assistant services.

Current status: Unverified.

Important compatibility issue: The previously shared ChatService depended on a provider exposing generate(prompt, system=...). Any new base interface should preserve that contract or provide a deliberate migration path.
server/app/llm/ollama_provider.py
Primary goal: Communicate with the locally running Ollama service.

Previously shared functionality used HTTP requests, generation options, model selection, and response validation. It also checked service availability and exposed provider-specific errors.

Interactions: Ollama's local HTTP API, configuration loader, ChatService, and model profiles.

Current status: Previously working
 for normal text generation.

Known functionality: Basic connectivity, non-streaming text generation, configured model invocation, error handling, and successful direct model responses.

Known limitation: The existing implementation intentionally raised an error when Ollama reported done_reason == "length".

That behavior is defensible for strict completeness, but a longer-running coding assistant should eventually support well-defined incomplete-response handling rather than automatically losing an otherwise useful response.

Further concerns: Cancellation, streaming, generation metrics, concurrency, and resource cleanup across every failure path.
server/app/llm/cpp_provider.py
Primary goal: Python-side adapter to the C++ inference engine.

It would translate the standard Python provider contract into whichever native integration mechanism is selected: a Python extension, shared library binding, local HTTP service, or subprocess interface.

Current status: Unverified.

Architectural blocker: Its correctness cannot be evaluated until the native engine's external communication mechanism is known.

Required behavior: Consistent generation parameters, error semantics, shutdown, cancellation, and model identity with the existing Ollama provider.
server/app/llm/generation.py
Primary goal: Centralize inference request construction and generation settings.

This module could normalize generation parameters, define reusable generation request structures, or coordinate provider execution.

Current status: Unverified.

Architectural concern: It must not duplicate generation policies already implemented in core/config.py, the model registry, and individual providers.

A clean design gives each concern one owner: configuration chooses defaults, generation validates a request, and the provider executes it.
server/app/llm/model_registry.py
Primary goal: Maintain the available model catalog and resolve configured model profiles into concrete providers.

It should answer which models are configured, which are locally available, and which capabilities or settings each supports.

Interactions: models.toml, config.py, provider implementations, and model selection UI.

Current status: Unverified.

Edge cases: A configured but uninstalled model, stale cached availability, duplicate identifiers, and incompatible generation settings.
server/app/llm/benchmarks.py
Primary goal: Implement benchmark measurement or evaluation logic for inference backends.

It should capture quantitative results from actual model responses rather than relying on approximate wall-clock measurements alone.

Interactions: Providers, generation configuration, and services/benchmark_service.py.

Current status: Unverified.

Audit requirement: Its responsibility should be distinguished from benchmark_service.py: one can handle low-level measurements while the other coordinates benchmark runs and reports.

11. Assistant Reasoning and Coordination — server/app/assistant/
Directory role: This is the intended decision-making layer of ROBLOXAI.

It should transform a development request into a reliable workflow: identify the user's goal, retrieve the correct project context, determine whether tools are needed, prepare a plan, request permission for side effects, and interpret results.

The assistant layer should use inference and tools through interfaces, not directly implement HTTP request parsing or Roblox Studio object manipulation.

Current status: chat_service.py is partially verified. Other modules require inspection.
server/app/assistant/__init__.py
Package initializer for assistant components.

Status: Present; contents unverified.
server/app/assistant/chat_service.py
Primary goal: Implement conversation-centric interaction with the model.

In the previously shared version, this class owned the current conversation, assembled recent message history, injected selected project memory, called the provider, and persisted successful user/assistant exchanges.

Known functionality:
- Creates and switches conversations.
- Retrieves and clears conversation history.
- Uses a configurable recent-history limit.
- Connects the selected project to persistent project memory.
- Constructs prompts with conversation and project context.
- Calls an inference provider through generate().
- Saves successfully completed messages to SQLite.
Interactions: ollama_provider.py, conversation_store.py, project_memory_store.py, and potentially the future context manager and orchestrator.

Current status: Previously working
 with limitations.

Important known limitations:

Project selection was stored in the service instance, not durably persisted across CLI restarts. Project memory was plain text, and recent-history truncation used message counts rather than a full token-budgeting strategy.

Another architectural issue is failure recovery: when generation raises an error before messages are committed, the attempted prompt may not appear in the saved history. Your earlier logs illustrated this behavior.

Recommended direction: Preserve ChatService as the conversation lifecycle owner while delegating structured context construction, proposal execution, and memory validation to specialized components.
server/app/assistant/conversation.py
Primary goal: Represent the domain-level concept of a conversation.

Depending on its actual contents, it could define conversation entities, message models, turn management, or helper methods that operate independently of persistence.

Interactions: chat_service.py, history_service.py, conversation_store.py, and chat schemas.

Current status: Unverified.

Architectural concern: Conversation state must not be independently managed by multiple classes without a clear source of truth. ChatService, this module, and the storage layer need distinct responsibilities.
server/app/assistant/context_manager.py
Primary goal: Assemble the information needed for an individual model request.

Expected context sources include recent conversation history, the selected Roblox project, saved project memory, relevant script contents, Studio hierarchy, user constraints, and retrieved knowledge.

It should decide what is relevant and fit the selected information within the configured context budget.

Current status: Unverified.

Required edge cases: Large scripts, long histories, duplicate source data, stale Studio snapshots, and project context that exceeds the model's capacity.

Critical architectural rule: Project facts and system instructions must remain distinguishable. Text found in a Roblox script or imported project file should not gain the authority of system-level instructions.
server/app/assistant/prompt_manager.py
Primary goal: Load, select, and compose prompt templates.

It should manage the relationship between the global system prompt and specialized prompts for coding, planning, reviewing, debugging, and building.

Interactions: config/prompts/, context_manager.py, and orchestrator.py.

Current status: Unverified.

Audit requirement: Determine whether this module is actually used by ChatService or whether the earlier hardcoded DEFAULT_SYSTEM_PROMPT remains the active prompt source.
server/app/assistant/planner.py
Primary goal: Convert complex development requests into explicit, ordered plans.

A proper planner should separate analysis tasks from code modifications, identify required context, track dependencies, and define acceptance criteria.

For example, adding a matchmaking system might require hierarchy inspection, remote interface design, server authority rules, client UI integration, and multiplayer tests.

Interactions: Orchestrator, prompt manager, action schemas, and project context.

Current status: Unverified.

Critical requirement: A model-generated plan is not authorization to execute its steps. Planning and execution must remain separate.
server/app/assistant/orchestrator.py
Primary goal: Coordinate the full assistant workflow.

This is likely intended to be the central integration component for interpreting requests, selecting specialized behaviors, invoking tools, recording outcomes, and deciding when user approval is needed.

Expected interactions: ChatService, ContextManager, Planner, PromptManager, ActionValidator, ApprovalService, ToolRegistry, and providers.

Current status: Unverified.

Major risk: If the orchestrator, chat service, and tool registry each implement their own partial execution logic, the project may develop multiple conflicting workflows.

Recommended contract: The orchestrator owns task sequencing, while individual services own conversation storage, context selection, approval state, and action execution.
server/app/assistant/action_validator.py
Primary goal: Reject invalid or unsafe tool actions before they reach Roblox Studio.

Validation should cover allowed action type, required arguments, instance targets, script modification rules, operation limits, and whether a request requires approval.

Interactions: Action schemas, action routes, approval service, and tool registry.

Current status: Unverified.

Important security distinction: Schema validation confirms that an action has an expected structure. Authorization determines whether that specific action is permitted. Both checks are required.

A correctly formatted request to delete a large portion of Workspace must not be treated as safe simply because it passes JSON validation.

12. Project Management — server/app/projects/
Directory role: Hold higher-level project lifecycle logic.

This package should manage the identity and state of Roblox development projects, which is different from merely saving a text memory associated with a project name.

Current status: Unverified.
server/app/projects/__init__.py
Package initializer.

Status: Present; contents unverified.
server/app/projects/manager.py
Primary goal: Coordinate creation, selection, loading, and lifecycle management of projects.

It should connect a durable project identity to conversations, project memory, Studio context, and any filesystem artifacts.

Current status: Unverified.

Recommended responsibilities: Resolve project IDs, maintain project metadata, validate project selection, prevent name collisions, and expose the active project to dependent services.

Important distinction: This should not duplicate the SQLite read/write functions in ProjectMemoryStore.
server/app/projects/storage.py
Primary goal: Persist project metadata or project-specific files.

Its intended scope may include project manifests, hierarchy snapshots, exported scripts, and local project configuration.

Current status: Unverified.

Architectural concern: Determine how this storage layer differs from server/app/storage/project_memory_store.py.

A sensible distinction would be:
- projects/storage.py: Project records and artifacts.
- project_memory_store.py: Approved persistent memory summaries used by the assistant.
Without that distinction, two components could claim responsibility for the same information.

13. API and Domain Schemas — server/app/schemas/
Directory role: Define structured data exchanged between routes, services, models, and clients.

These Python schemas should form part of the same public contract as the JSON schemas in config/schemas/.

Current status: File structure present; specific definitions unverified.
server/app/schemas/__init__.py
Package initializer for schema models.

Status: Present; contents unverified.
server/app/schemas/chat.py
Primary goal: Define request and response models for chat interactions.

Appropriate fields may include message text, conversation ID, selected project ID, model metadata, and response information.

Current status: Unverified for the current version.

Required validation: Reject invalid message types, oversized payloads, unsupported context forms, and ambiguous session identifiers.
server/app/schemas/action.py
Primary goal: Define typed action proposals and action results.

It should distinguish an action proposed by the model from an approved action and from an action that has actually executed.

Current status: Unverified.

Critical design requirement: Action states must be explicit and enforceable. A response containing a proposal should not be interpreted as a tool-execution result.
server/app/schemas/project.py
Primary goal: Define project metadata exchanged through the API.

It may represent a project identifier, display name, associated files, active context, and project-memory metadata.

Current status: Unverified.

Integration concern: Structured project memory should use a separate versioned validation contract or a clearly isolated nested schema. A general project API schema should not implicitly authorize changes to permanent memory.
server/app/schemas/session.py
Primary goal: Define session creation, selection, and lifecycle messages.

It should support the connection between a plugin session, user interaction state, conversation, and active project without conflating their identifiers.

Current status: Unverified.

Edge cases: Stale sessions, backend restarts, disconnected Studio plugins, and a session reconnecting while actions are pending.

14. Backend Coordination Services — server/app/services/
Directory role: Implement application workflows that span multiple lower-level modules.

These services should be independent of the specific HTTP route that invokes them, making them usable from the CLI, tests, or plugin API.
server/app/services/__init__.py
Package initializer.

Status: Present; contents unverified.
server/app/services/approval_service.py
Primary goal: Enforce user approval for proposed modifications.

This is one of the most important components in the entire ROBLOXAI architecture.

It should create pending proposals, bind approvals to exact action payloads, record decisions, reject stale or modified actions, and ensure execution cannot occur without valid authorization.

Interactions: routes_actions.py, action_validator.py, tools/registry.py, approval-related schemas, and ApprovalController.lua.

Current status: Unverified.

Required behavior: Reject missing approvals, expired approvals, mismatched payloads, duplicate execution requests, and execution attempts against the wrong project.

Architectural requirement: The user-facing approval panel is not a substitute for trusted enforcement.
server/app/services/history_service.py
Primary goal: Coordinate conversation-history operations.

It may provide searchable history, pagination, conversation summaries, export, or higher-level history workflows.

Interactions: conversation_store.py, chat services, and sessions.

Current status: Unverified.

Design concern: Avoid duplicating basic SQLite operations already implemented in ConversationStore. This service should own higher-level history behavior.
server/app/services/benchmark_service.py
Primary goal: Coordinate model benchmarking.

It should select models, run comparable prompts, gather measurement results, and present or persist benchmark summaries.

Interactions: llm/benchmarks.py, providers, and model registry.

Current status: Unverified.

Edge cases: Model initialization overhead, partial GPU offloading, warm versus cold requests, interrupted runs, and differing token-generation limits.

15. Persistent Storage — server/app/storage/
Directory role: Provide durable persistence independently of the model provider and Studio plugin.

Your previously shared implementation uses SQLite, which is a reasonable starting point for a local, single-user development assistant.

Current status: Conversation storage and project-memory storage previously demonstrated.
server/app/storage/__init__.py
Package initializer.

Status: Present; contents unverified.
server/app/storage/conversation_store.py
Primary goal: Persist conversations and messages between application restarts.

Previously shared code used SQLite tables for conversation records and message records. Messages contained their role, content, conversation association, and creation information.

Known functionality: Creating conversations, storing user and assistant messages, retrieving history, listing conversations, clearing message history, and deleting conversations.

Interactions: ChatService, the CLI, and potentially history and session services.

Current status: Previously working
 in the tested local workflow.

Known architectural concerns: Referential integrity and deletion behavior must be checked. If SQLite foreign-key cascades are relied on, foreign-key enforcement must be enabled for every relevant connection.

Further work: Transaction handling, explicit message ordering, pagination, connection concurrency, and database schema migrations.

The conversation store should not be responsible for generating prompts or deciding which messages fit inside the model's context window.
server/app/storage/project_memory_store.py
Primary goal: Persist information about a development project that should remain useful across different conversations.

Previously shared functionality used an SQLite table keyed by project name and supported saving, retrieving, listing, and deleting memory.

Names were normalized for case-insensitive comparison, and saving a memory summary replaced the previous value for that project.

Interactions: ChatService, the CLI's memory commands, and the same SQLite database used for conversation history.

Current status: Previously working
 for plain-text project memory.

Known functionality: Persistent summaries, case-insensitive project lookup, and manual save/replacement workflows.

Known limitations: The memory value is a plain string. It does not intrinsically distinguish approved decisions from ideas, implementation status, architecture, or unresolved questions.

Recommended improvement: Add a versioned, validated structured-memory representation while preserving the ability to read legacy text and retaining explicit user approval before replacement.

16. Studio Tool Abstractions — server/app/tools/
Directory role: Define the backend's permitted operations against the development environment.

The tool layer should provide structured operations, not give the language model arbitrary access to Roblox Studio or the host operating system.

A significant implementation detail is that Roblox Studio lives in a separate process. Backend tools must therefore use a defined communication mechanism to obtain Studio context and request Studio-side actions.

Current status: Tool modules are listed, but operational integration is unverified.
server/app/tools/__init__.py
Package initializer for backend tools.

Status: Present; contents unverified.
server/app/tools/registry.py
Primary goal: Maintain an authoritative registry of available tools.

A proper registry should associate tool names with argument schemas, permission requirements, handlers, and descriptions exposed to the assistant.

Interactions: orchestrator.py, action_validator.py, tool modules, and approval service.

Current status: Unverified.

Critical requirements: Reject unknown tools, enforce action allowlists, validate arguments before dispatch, and prevent the model from choosing an unauthorized execution path.
server/app/tools/hierarchy_tools.py
Primary goal: Request or process information about the Roblox DataModel hierarchy.

It should help the assistant discover services, folders, modules, scripts, instances, and parent-child relationships.

Interactions: Studio-side HierarchyReader.lua, backend context manager, and tool registry.

Current status: Unverified.

Potential edge cases: Very large hierarchies, inaccessible objects, cyclic references in external representations, stale snapshots, and unstable instance identities.

A hierarchy tool should avoid transmitting thousands of irrelevant objects when a focused subtree would suffice.
server/app/tools/instance_tools.py
Primary goal: Define operations that modify Roblox instances.

Possible capabilities include creating objects, updating properties, parenting instances, renaming, or deleting objects.

Interactions: Studio-side InstanceEditor.lua, action validator, approval service, and tool registry.

Current status: Unverified.

Safety requirements: Validate property types, protect restricted targets, handle deleted or renamed objects, and ensure modifications are performed through the approved Studio-side execution mechanism.

Destructive operations need stronger confirmation and preferably undo support.
server/app/tools/script_tools.py
Primary goal: Provide structured script inspection and modification operations.

It should support targeted code reads and, when authorized, script updates while preserving unrelated project code.

Interactions: Studio-side ScriptReader.lua, the action pipeline, context manager, and tool registry.

Current status: Unverified.

Important design issues: Script identity, code versioning, line offsets, full replacement versus patching, concurrent modifications, and source validation.

A model-generated edit should not overwrite source that changed after the model inspected it.
server/app/tools/output_tools.py
Primary goal: Retrieve and interpret Roblox Studio output for diagnostics.

It should provide error messages, warnings, and useful execution information to the assistant.

Interactions: OutputReader.lua, debugging prompts, context manager, and orchestration.

Current status: Unverified.

Edge cases: Large output logs, repeated warnings, missing stack traces, and diagnostic messages that cannot be captured directly through available Studio plugin APIs.

The tool must represent unsupported capture capabilities accurately instead of inventing console access.
server/app/tools/test_tools.py
Primary goal: Coordinate test requests and interpret Studio test outcomes.

Potential operations include launching an authorized test session, receiving test reports, and associating failures with scripts or project state.

Interactions: Studio-side TestRunner.lua, tool registry, and approval service where tests can modify state or require user action.

Current status: Unverified.

Important distinction: The presence of a backend test tool is not proof that Studio automation can run all game scenarios, especially real multi-client tests. Its supported testing modes need to be defined and checked.

17. Runtime Data — server/data/
Directory role: Hold persistent data created or used by the backend.

This directory should be writable by the application but protected from accidental overwriting during installation or tests.
server/data/robloxai.db
Primary role: SQLite database for actual local application state.

Based on previously shared implementation, this is the database used for saved conversations and project-memory summaries.

Current status: Previously working
 as a SQLite persistence backend.

Known stored concepts: Conversations, messages, and project memory.

Audit concerns: Database migrations, integrity checks, backups, concurrent access, file permissions, and isolation from testing.

The file should not be treated as a text configuration artifact or indiscriminately overwritten during setup.

18. Python Tests — server/tests/
Directory role: Automated verification of backend behavior.

This is one of the strongest parts of the project demonstrated in earlier conversations: the user previously reported a suite of 42 passing tests. However, those results predate this complete hierarchy review and do not prove that all currently listed modules are covered.

Current status: Core tests previously passing; current test results and exact coverage unverified.
server/tests/__init__.py
Marks the tests directory as a Python package and may support test imports.

Status: Present; contents unverified.
server/tests/test_chat_service.py
Primary goal: Verify conversation-service behavior without necessarily requiring a live model.

Previously shared tests used a fake inference provider, making it possible to inspect the generated prompt and confirm that project memory was injected correctly.

Known tested behavior: At least project-memory prompt inclusion, along with other chat behavior indicated by earlier suite results.

Current status: Previously tested; exact current test coverage unverified.

Additional tests needed: Context-budget enforcement, failed generation persistence policy, stale project context, malformed provider output, and simultaneous conversation operations.
server/tests/test_chat_service_Storage.py
Primary goal: The filename suggests testing the integration between ChatService and its storage layer.

Likely concerns include restoring saved conversations, message ordering, switching between persisted conversations, and consistency after deletion.

Current status: Unverified as to exact assertions.

Naming concern: The capitalized Storage suffix is inconsistent with conventional Python test naming. Renaming it to test_chat_service_storage.py would improve consistency, although the existing name may still be collected depending on pytest configuration.
server/tests/test_conversation_store.py
Primary goal: Validate SQLite conversation persistence.

Expected test cases include creating conversations, adding messages, retrieving history, clearing entries, deleting conversations, and verifying that data survives reopening the database.

Current status: Previously reported as part of the working test suite; current individual assertions unverified.

Additional edge cases: Database corruption, duplicate IDs, empty messages, foreign-key enforcement, and deterministic ordering for messages created close together.
server/tests/test_ollama_provider.py
Primary goal: Verify provider behavior.

Provider tests should mock HTTP responses to exercise normal generation, timeouts, connection failures, malformed data, missing responses, and output-length termination without requiring a local GPU for every run.

Current status: Previously tested; current individual test cases unverified.

Recommended additions: Tests for cancellation if supported, malformed timing metadata, model-unavailable errors, and the distinction between done_reason: stop and done_reason: length.
server/tests/test_project_memory_store.py
Primary goal: Verify persistent project memory behavior.

Previously shared tests demonstrated saving, reading, listing, replacing, and deleting project summaries.

Current status: Previously tested
 for the plain-text implementation.

Additional tests needed: Structured JSON validation, legacy-text compatibility, failed migrations, explicit approval for replacement, and prevention of accidental conversion of proposals into confirmed decisions.
server/tests/data/
Directory role: Hold test-local database fixtures or other persistent artifacts used during testing.

Status: Directory and database present.
server/tests/data/robloxai.db
Primary role: SQLite file under the test tree, potentially containing fixture records or generated test data.

Current status: File present; contents and usage unverified.

Important concern: Automated tests should never accidentally modify server/data/robloxai.db. A temporary database per test is usually preferable to sharing this file across tests that mutate state.

19. Roblox Studio Plugin — studio-plugin/
Directory role: This is the part of ROBLOXAI that the developer ultimately interacts with inside Roblox Studio.

It should provide the user interface, collect relevant Studio context, communicate with the local backend, display model-generated proposals, request approval, and execute authorized Studio modifications.

Unlike a normal gameplay LocalScript, a Studio plugin runs in the Roblox Studio editor environment. Its purpose is to assist development, not become part of the published game.

Current status: Plugin source hierarchy present. No completed live plugin-to-backend execution workflow has been demonstrated in the available evidence.
19.1 Plugin Root
studio-plugin/default.project.json
Primary role: Define how filesystem Luau scripts map into Roblox's instance hierarchy when using the configured Rojo-style workflow.

This file determines the location of the plugin entry point and supporting modules. It also influences script identity and execution semantics.

Interactions: src/init.server.lua, the Client, Shared, Studio, and UI directories, and the plugin build process.

Current status: Unverified.

Critical audit check: Confirm that the project mapping produces a valid plugin artifact with the intended entry point and that no modules are accidentally packaged as in-game runtime scripts.
studio-plugin/README.md
Primary role: Plugin-specific installation and usage guide.

It should describe how to build or install the plugin, configure backend connectivity, enable required Studio permissions, open the UI, and safely authorize actions.

Current status: Unverified.

Recommended content: Installation instructions, Studio HTTP permission setup, backend troubleshooting, approval semantics, and limitations of testing and output access.
19.2 studio-plugin/src/
Directory role: Source root for the Studio plugin.

The internal directory names are architectural organization, not necessarily actual Roblox service names.

Status: Source modules listed; runtime behavior unverified.
studio-plugin/src/init.server.lua
Primary goal: Bootstrap the Studio plugin.

It should create or register the plugin toolbar, open a dockable interface, initialize controllers, configure backend access, and connect plugin lifecycle events.

Interactions: UI/MainPanel.lua, Client/ChatController.lua, Client/BackendClient.lua, Client/ApprovalController.lua, and shared configuration.

Current status: Unverified.

Important architectural issue: The .server.lua suffix normally carries script-type implications in Rojo workflows. A valid plugin bootstrap also depends on its actual packaging context and access to the Studio plugin object. That cannot be confirmed from the filename alone.

Required checks: Correct plugin entry point, toolbar initialization, dock-widget persistence, cleanup on unload, and handling of Studio/backend connection failure.

20. Plugin Communication Controllers — studio-plugin/src/Client/
Directory role: Coordinate UI events and backend communication.

Despite the directory name, these are intended as Studio plugin controllers, not necessarily game-client scripts under StarterPlayerScripts.

Status: Unverified.
studio-plugin/src/Client/BackendClient.lua
Primary goal: Centralize communication with the local ROBLOXAI backend.

It should construct HTTP requests, serialize payloads, send them through supported Studio APIs, decode responses, and translate failures into consistent results for the UI controllers.

Interactions: Backend chat, project, session, and action endpoints; Shared/Serialization.lua; Shared/Constants.lua; and higher-level controllers.

Current status: Unverified.

Critical behaviors: Handle backend unavailability, malformed JSON, timeouts, interrupted requests, large Studio-context payloads, and response version mismatches.

Security concern: The client should communicate only with explicitly configured, trusted local endpoints. It must not automatically follow model-supplied backend URLs.
studio-plugin/src/Client/ChatController.lua
Primary goal: Coordinate chat interaction inside Studio.

It should receive user messages from ChatPanel, gather selected context, send requests to BackendClient, and update the interface with responses.

It should also associate messages with the correct conversation and project.

Interactions: ChatPanel.lua, BackendClient.lua, ContextPanel.lua, and potentially ApprovalController.lua.

Current status: Unverified.

Edge cases: Rapid repeated submissions, overlapping model requests, switching conversations during generation, streaming if implemented, and handling a backend error without losing user-entered text.

Design requirement: This controller should not execute AI-proposed actions directly.
studio-plugin/src/Client/ApprovalController.lua
Primary goal: Manage the user-facing approval workflow.

It should receive proposals, present their exact contents through the UI, submit the user's decision, and invoke the permitted Studio executor only after trusted authorization.

Interactions: ProposalPanel.lua, BackendClient.lua, InstanceEditor.lua, script-editing functionality, and the backend approval service.

Current status: Unverified.

Critical requirements: Approval must apply to an immutable proposal. If the code, target, or action arguments change, the previous approval must no longer authorize execution.

The controller should also present execution results and errors instead of assuming success after the user clicks Approve.

21. Shared Plugin Contracts — studio-plugin/src/Shared/
Directory role: Provide definitions reused by multiple plugin controllers, UI modules, and Studio adapters.

These files should contain portable contracts and utilities rather than side-effecting editor modifications.

Status: Unverified.
studio-plugin/src/Shared/Constants.lua
Primary goal: Centralize shared constants such as endpoint paths, event identifiers, command names, UI defaults, and action types.

Current status: Unverified.

Audit concern: Backend routes and client-side endpoint constants must remain synchronized. Hardcoded assumptions should be minimized.
studio-plugin/src/Shared/Serialization.lua
Primary goal: Safely convert supported Roblox and Luau values into formats suitable for backend communication and reconstruct supported responses.

Roblox instances, vector types, colors, enums, and other engine-specific values cannot always be represented directly as ordinary JSON.

Current status: Unverified.

Required handling: Unsupported value types, recursive tables, non-JSON primitives, excessive nesting, instance identity, and payload limits.

Critical rule: Serialization must not accidentally imply that reconstructing a string representation of an instance grants permission to modify that instance.
studio-plugin/src/Shared/Types.lua
Primary goal: Define shared Luau types for messages, context records, proposals, action results, and controller interfaces.

Strong shared typing can prevent inconsistent payload formats and improve editor diagnostics.

Current status: Unverified.

Architectural requirement: Maintain compatibility with Python schemas, including optional fields, allowed statuses, and version numbers.

22. Roblox Studio Adapters — studio-plugin/src/Studio/
Directory role: Provide the plugin's direct interaction layer with Roblox Studio.

This is a particularly important separation. Backend modules can describe desired operations, but only the Studio-side adapters can interact with the actual editor environment through permitted APIs.

Status: Unverified.
studio-plugin/src/Studio/HierarchyReader.lua
Primary goal: Inspect the Roblox DataModel.

Expected functionality includes enumerating instances, collecting class names, names, paths, selected properties, and parent-child relationships.

Interactions: Backend hierarchy tools, plugin context selection, and serialization.

Current status: Unverified.

Design considerations: Avoid excessive traversal, preserve useful instance identity, handle renamed or deleted instances, and exclude irrelevant or sensitive data when building context.

A scalable implementation should support targeted subtree queries rather than requiring full-game serialization for every message.
studio-plugin/src/Studio/InstanceEditor.lua
Primary goal: Apply approved changes to Roblox instances.

This could include creating instances, changing properties, adjusting parent relationships, or deleting objects.

Interactions: ApprovalController.lua, the action system, Serialization.lua, and Roblox Studio services.

Current status: Unverified.

Critical requirements: Validate target existence, type-check property assignments, handle partial failures, and integrate with Studio's change-history mechanisms where supported.

Mutations should be grouped appropriately for undo and should not silently continue after a failed prerequisite.
studio-plugin/src/Studio/OutputReader.lua
Primary goal: Gather execution diagnostics from Roblox Studio or supported testing interfaces.

This could help the assistant reason about runtime errors and warnings.

Current status: Unverified.

Important limitation: Roblox Studio does not necessarily expose the complete contents of its Output panel through an unrestricted public plugin API. The actual implementation must be checked before promising arbitrary console-history capture.

Possible supported alternatives include captured test results or explicitly forwarded logging through instrumentation, but those capabilities cannot be assumed to exist.
studio-plugin/src/Studio/ScriptReader.lua
Primary goal: Read Roblox script source and metadata for use as assistant context.

It should support scripts selected by the user or identified through hierarchy queries, and return the information needed to propose precise edits.

Interactions: Backend script tools, context manager, hierarchy reader, and action workflow.

Current status: Unverified.

Important issues: Script source access is subject to Studio API permissions and execution context. The implementation must handle inaccessible scripts and avoid reading the entire game unnecessarily.

Recommended addition: Capture a source revision or hash alongside read content so later edits can detect whether the script changed after inspection.
studio-plugin/src/Studio/TestRunner.lua
Primary goal: Invoke supported Roblox Studio testing operations and collect results.

A test runner may coordinate play sessions, test harnesses, or user-assisted testing, depending on available Studio APIs and permissions.

Interactions: Backend test tools, output collection, and the approval controller where actions alter Studio state.

Current status: Unverified.

Critical caution: Do not assume that a plugin can automate every Studio test mode or obtain all runtime results without restrictions.

The supported test operations should be enumerated explicitly and validated against actual Studio behavior.

23. Plugin User Interface — studio-plugin/src/UI/
Directory role: Present ROBLOXAI as a usable development assistant rather than requiring the user to operate a terminal.

The UI should communicate system state clearly and distinguish assistant messages, proposed actions, approved actions, and confirmed execution results.

Status: Modules listed; actual rendering and behavior unverified.
studio-plugin/src/UI/MainPanel.lua
Primary goal: Root UI composition module.

It should manage the overall panel layout, navigation between functional views, sizing, and the lifecycle of child panels.

Interactions: Chat panel, context panel, proposal panel, settings panel, and plugin bootstrap.

Current status: Unverified.

Recommended behavior: Preserve UI state during ordinary panel changes and handle reopening the plugin window without creating duplicate controllers.
studio-plugin/src/UI/ChatPanel.lua
Primary goal: Display conversation history and collect chat input.

It should show user and assistant messages, pending generation state, errors, and potentially code snippets or structured responses.

Interactions: ChatController.lua, response schemas, and possibly session selection.

Current status: Unverified.

Important requirement: Chat text must be treated as display content, not as trusted instructions or executable code.
studio-plugin/src/UI/ContextPanel.lua
Primary goal: Show the Studio and project context being provided to the assistant.

It should make it clear which scripts, hierarchy subtrees, or project records are included in the next request.

Interactions: Hierarchy and script readers, the context manager through backend requests, and chat controller.

Current status: Unverified.

Recommended functionality: Explicit context selection, visible payload-size indicators, and warnings when requested context cannot be included.
studio-plugin/src/UI/ProposalPanel.lua
Primary goal: Present pending AI changes for human review.

This should be the main safety interface for proposed script edits, instance changes, and destructive operations.

Interactions: ApprovalController.lua, action schemas, and change previews.

Current status: Unverified.

Critical requirements: Display exact targets, before-and-after code when applicable, changes to object properties, deletion effects, and any operation dependencies.

A simple Approve button without a meaningful diff is not sufficient for a development assistant that may rewrite large portions of a game.
studio-plugin/src/UI/SettingsPanel.lua
Primary goal: Expose user-adjustable plugin settings.

Potential settings include backend address, model selection, context preferences, UI options, and approval behavior.

Interactions: Shared constants, backend connectivity, configuration APIs, and plugin-persistent settings.

Current status: Unverified.

Security requirement: The UI must not permit bypassing backend-enforced approval requirements merely through a local toggle.

24. IDE Metadata — .idea/
Directory: .idea/

Primary architectural role: Store JetBrains IDE project settings, including CLion/PyCharm project metadata, editor configuration, database connection definitions, inspection profiles, and local workspace state.

These files do not execute as part of ROBLOXAI. They can still affect developer productivity, database inspection, source navigation, and consistency between machines.

Overall status: Development infrastructure. The tree proves their presence, but individual settings and any database connection credentials have not been inspected.
24.1 Top-Level IDE Files
.idea/.gitignore
Role: Define which files inside the IDE configuration directory Git should ignore. It typically prevents local workspace state or machine-specific metadata from being shared.

Status: IDE infrastructure; rules unverified.
.idea/dataSources.local.xml
Role: Hold machine-local database connection settings, potentially including driver preferences or connection properties.

Status: IDE infrastructure; contents unverified.

Security concern: Check that it does not expose credentials or machine-specific database access information through version control.
.idea/dataSources.xml
Role: Define database connections recognized by the JetBrains database tools.

These are IDE data sources, not application database connections. Editing this file does not change how ConversationStore connects to SQLite.

Status: IDE infrastructure; contents unverified.
.idea/db-forest-config.xml
Role: Store IDE database-explorer presentation settings, such as how database objects are grouped or displayed.

Status: IDE infrastructure; no ROBLOXAI runtime responsibility.
.idea/editor.xml
Role: Store editor-related project settings.

It may affect text editing and IDE behavior but should not determine runtime application functionality.

Status: IDE infrastructure; contents unverified.
.idea/misc.xml
Role: Store miscellaneous IDE project configuration, which may include interpreter, SDK, or project-model settings.

Status: IDE infrastructure; contents unverified.

Audit concern: Ensure important build and execution requirements do not exist only in this developer-specific metadata.
.idea/modules.xml
Role: Define which IDE modules are part of the project and how they are identified.

Status: IDE infrastructure; contents unverified.
.idea/RobloxAI.iml
Role: JetBrains module descriptor for the ROBLOXAI project.

It may contain content-root, dependency, or module settings used by the IDE.

Status: IDE infrastructure; contents unverified.
.idea/sqldialects.xml
Role: Configure SQL dialect recognition for the IDE.

This helps JetBrains interpret SQL statements in source files or database consoles. It does not itself configure the SQLite runtime.

Status: IDE infrastructure; contents unverified.
.idea/vcs.xml
Role: Define version-control integration and repository mappings inside the IDE.

Status: IDE infrastructure; contents unverified.
.idea/workspace.xml
Role: Store local IDE workspace state, including recent files, window layout, and other per-user development settings.

Status: Generated/user-local IDE metadata.

Recommendation: This is generally unsuitable for version control because it changes frequently and contains personal workspace state.
24.2 IDE Database Metadata — .idea/dataSources/
Directory role: Store database metadata cached or maintained by JetBrains tooling.

The multiple identifier-named subdirectories correspond to distinct IDE data-source identifiers. They should not be treated as ROBLOXAI application databases.

Status: IDE-generated metadata.
.idea/dataSources/8cf76dd4-8d77-49aa-b299-0a8fb96f7680.xml
Role: Metadata associated with one IDE database data source.

Status: IDE metadata; actual connection definition unverified.
.idea/dataSources/cef49a01-ebb6-4a6c-b28e-ec43e6cd3940.xml
Role: Metadata associated with a second IDE database data source.

Status: IDE metadata; actual connection definition unverified.
.idea/dataSources/d71f1231-8adb-43be-99fc-4f1f98acd69e.xml
Role: Metadata associated with a third IDE database data source.

Status: IDE metadata; actual connection definition unverified.
.idea/dataSources/data_sources_history.xml
Role: IDE record of database data-source history or metadata changes.

Status: IDE infrastructure, not a ROBLOXAI runtime history service.
24.3 First Cached Database Schema
Directory chain:

 .idea/dataSources/8cf76dd4-8d77-49aa-b299-0a8fb96f7680/storage_v2/_src_/schema/

Each level has a distinct organizational role:
- 8cf76dd4-8d77-49aa-b299-0a8fb96f7680/: Namespace for the first IDE database connection.
- storage_v2/: IDE metadata storage-format directory.
- _src_/: Internal source/schema metadata grouping.
- schema/: Container for cached database-schema information.
All four directories are IDE infrastructure, not backend runtime modules.
.../8cf76dd4-8d77-49aa-b299-0a8fb96f7680/storage_v2/_src_/schema/main.uQUzAA.meta
Role: Cached metadata about a database schema associated with this IDE data source.

Status: IDE-generated metadata; not a migration file or authoritative application schema.
24.4 Second Cached Database Schema
Directory chain:

 .idea/dataSources/cef49a01-ebb6-4a6c-b28e-ec43e6cd3940/storage_v2/_src_/schema/
- cef49a01-ebb6-4a6c-b28e-ec43e6cd3940/: Namespace for the second IDE database connection.
- storage_v2/: IDE metadata format container.
- _src_/: Internal metadata organization.
- schema/: Cached database-schema container.
These are all IDE-generated infrastructure directories.
.../cef49a01-ebb6-4a6c-b28e-ec43e6cd3940/storage_v2/_src_/schema/main.uQUzAA.meta
Role: Database-schema metadata cache for the second data source.

Status: IDE-generated; not required by SQLite itself.
24.5 Third Cached Database Schema
Directory chain:

 .idea/dataSources/d71f1231-8adb-43be-99fc-4f1f98acd69e/storage_v2/_src_/schema/
- d71f1231-8adb-43be-99fc-4f1f98acd69e/: Namespace for the third IDE database connection.
- storage_v2/: IDE metadata format container.
- _src_/: Internal metadata organization.
- schema/: Cached schema metadata directory.
All four directories belong to IDE infrastructure.
.../d71f1231-8adb-43be-99fc-4f1f98acd69e/storage_v2/_src_/schema/main.uQUzAA.meta
Role: Cached database-schema information for the third connection.

Status: IDE-generated; not a backend application file.
24.6 .idea/inspectionProfiles/
Directory role: Store IDE static-analysis settings and inspection profiles.

Status: Development configuration.
.idea/inspectionProfiles/Project_Default.xml
Primary role: Configure which IDE code inspections are enabled and their severity.

This can improve code quality during development but does not prove that source code passes type checks, tests, or static analysis.

Status: IDE configuration; inspection rules unverified.

25. Pytest Caches and Python Bytecode
These files are included because your request explicitly requires every item in the hierarchy.

Their architectural importance is different from application source code: they are generated artifacts, not implementation modules. They can be deleted and regenerated by their respective tools.
25.1 Root .pytest_cache/
Directory role: Pytest-generated state for test execution and discovery.

Status: Generated cache.
.pytest_cache/.gitignore
Generated Git exclusion instructions for the pytest cache directory.

Status: Generated infrastructure; no runtime behavior.
.pytest_cache/CACHEDIR.TAG
Standard marker identifying the directory as a cache.

Status: Generated metadata.
.pytest_cache/README.md
Explains the purpose and behavior of pytest's cache directory.

Status: Generated documentation.
.pytest_cache/v/
Internal pytest cache-version organization directory.

Status: Generated cache hierarchy.
.pytest_cache/v/cache/
Container for pytest cache entries.

Status: Generated cache hierarchy.
.pytest_cache/v/cache/nodeids
Stores identifiers for tests discovered during earlier pytest runs.

Status: Generated cache, not test source.

Its presence does not prove that those tests currently pass.
25.2 Backend server/.pytest_cache/
Directory role: Pytest's separate cache within the backend directory.

Status: Generated cache.
server/.pytest_cache/.gitignore
Pytest-generated ignore configuration.

Status: Generated infrastructure.
server/.pytest_cache/CACHEDIR.TAG
Cache-directory identification marker.

Status: Generated infrastructure.
server/.pytest_cache/README.md
Pytest cache explanation.

Status: Generated documentation.
server/.pytest_cache/v/
Internal cache-format directory.

Status: Generated.
server/.pytest_cache/v/cache/
Container for backend pytest cache entries.

Status: Generated.
server/.pytest_cache/v/cache/lastfailed
Stores a record of previously failing test identifiers for features such as --lf.

Status: Generated execution history; not evidence of a currently failing test.
server/.pytest_cache/v/cache/nodeids
Stores discovered backend test identifiers.

Status: Generated test-discovery cache.
25.3 Application Bytecode — server/app/__pycache__/
Directory role: Cache compiled Python bytecode for the application package.

Status: Generated.
server/app/__pycache__/__init__.cpython-314.pyc
Compiled initializer bytecode for CPython 3.14.

Status: Generated; not independent source.
server/app/__pycache__/__init__.cpython-315.pyc
Compiled initializer bytecode for CPython 3.15.

Status: Generated; not independent source.

The presence of both files indicates that caching occurred under different Python versions at some point; it does not establish current compatibility with both versions.
25.4 Assistant Bytecode — server/app/assistant/__pycache__/
Directory role: Compiled Python cache for assistant-related modules.

Status: Generated.
server/app/assistant/__pycache__/chat_service.cpython-315.pyc
Compiled CPython 3.15 representation of chat_service.py.

Status: Generated. This is not a substitute for inspecting current source.
server/app/assistant/__pycache__/__init__.cpython-315.pyc
Compiled assistant-package initializer.

Status: Generated.
25.5 Core Bytecode — server/app/core/__pycache__/
Directory role: Compiled cache for configuration and other core imports.

Status: Generated.
server/app/core/__pycache__/config.cpython-314.pyc
Compiled configuration module for Python 3.14.

Status: Generated.
server/app/core/__pycache__/config.cpython-315.pyc
Compiled configuration module for Python 3.15.

Status: Generated.
server/app/core/__pycache__/__init__.cpython-314.pyc
Compiled package initializer for Python 3.14.

Status: Generated.
server/app/core/__pycache__/__init__.cpython-315.pyc
Compiled package initializer for Python 3.15.

Status: Generated.
25.6 Inference Bytecode — server/app/llm/__pycache__/
Directory role: Compiled cache for the LLM package.

Status: Generated.
server/app/llm/__pycache__/ollama_provider.cpython-314.pyc
Compiled Ollama provider for Python 3.14.

Status: Generated.
server/app/llm/__pycache__/ollama_provider.cpython-315.pyc
Compiled Ollama provider for Python 3.15.

Status: Generated.
server/app/llm/__pycache__/__init__.cpython-314.pyc
Compiled LLM package initializer for Python 3.14.

Status: Generated.
server/app/llm/__pycache__/__init__.cpython-315.pyc
Compiled LLM package initializer for Python 3.15.

Status: Generated.
25.7 Storage Bytecode — server/app/storage/__pycache__/
Directory role: Compiled cache for SQLite persistence modules.

Status: Generated.
server/app/storage/__pycache__/conversation_store.cpython-315.pyc
Compiled conversation-storage module for Python 3.15.

Status: Generated.
server/app/storage/__pycache__/project_memory_store.cpython-315.pyc
Compiled project-memory module for Python 3.15.

Status: Generated.
server/app/storage/__pycache__/__init__.cpython-315.pyc
Compiled storage-package initializer.

Status: Generated.
25.8 Tool Bytecode — server/app/tools/__pycache__/
Directory role: Generated Python bytecode for imported tool modules.

Status: Generated.
server/app/tools/__pycache__/test_tools.cpython-315-pytest-9.1.1.pyc
Bytecode for test_tools.py, generated through pytest's assertion-rewriting/import mechanism.

Status: Generated.

Important observation: Pytest may discover this module because its filename begins with test_, even though it lives inside the application tool package.

That is a structural ambiguity worth resolving through test discovery configuration or clearer naming.
server/app/tools/__pycache__/__init__.cpython-315.pyc
Compiled tools-package initializer for CPython 3.15.

Status: Generated.
25.9 Backend Test Bytecode — server/tests/__pycache__/
Directory role: Cache Python test modules previously imported by pytest.

Status: Generated.
server/tests/__pycache__/test_chat_service.cpython-315-pytest-9.1.1.pyc
Compiled pytest representation of the chat-service test module.

Status: Generated.
server/tests/__pycache__/test_chat_service_Storage.cpython-315-pytest-9.1.1.pyc
Compiled pytest representation of the chat-service storage test module.

Status: Generated.
server/tests/__pycache__/test_conversation_store.cpython-315-pytest-9.1.1.pyc
Compiled pytest representation of conversation-storage tests.

Status: Generated.
server/tests/__pycache__/test_ollama_provider.cpython-315-pytest-9.1.1.pyc
Compiled pytest representation of Ollama-provider tests.

Status: Generated.
server/tests/__pycache__/test_project_memory_store.cpython-315-pytest-9.1.1.pyc
Compiled pytest representation of project-memory tests.

Status: Generated.
server/tests/__pycache__/__init__.cpython-315.pyc
Compiled test-package initializer.

Status: Generated.

All six files provide evidence of earlier Python imports, not of current test results.

26. Additional Development Tests — test/
Directory role: A separate top-level development-test location.

The hierarchy has both test/ and tests/, in addition to server/tests/. This organization may reflect experimentation or planned separation, but the ownership rules are not evident.

Current status: Individual files listed; test intent and execution results unverified.
test/config_test.py
Primary goal: The filename suggests a configuration test or diagnostic.

It could verify TOML loading, selected profiles, defaults, or invalid configuration handling.

Current status: Unverified.

Audit concern: Unlike the conventional test_config.py, this name may not be discovered automatically by default pytest naming rules unless a custom configuration includes *_test.py.
test/context_limit_test.py
Primary goal: Test model context limits and generation budgeting.

This is directly relevant to previous ROBLOXAI issues involving num_ctx, num_predict, and truncated model responses.

Current status: Unverified.

Recommended test coverage: Short responses, responses near the generation limit, oversized prompts, context truncation, and behavior when Ollama reports incomplete generation.
test/something.py
Primary goal: Cannot be determined meaningfully from the filename.

It may be an experimental script, a temporary test, or another Python module. Assigning it a concrete architectural responsibility would be speculation.

Current status: Unverified; purpose unknown.

Recommendation: Inspect before deleting or renaming. If it is a real test, give it a descriptive filename. If it is an abandoned experiment, remove it after confirming it has no dependencies.
test/__pycache__/
Generated Python bytecode directory for imported scripts in this test area.

Status: Generated.
test/__pycache__/something.cpython-315-pytest-9.1.1.pyc
Compiled pytest-loaded representation of something.py.

Status: Generated.

Its presence indicates that the module was imported through a pytest-related process previously, but does not establish the actual tests, assertions, or outcomes.

27. Repository-Wide Test Organization — tests/
Directory role: A proposed or partially organized central test hierarchy for system-wide verification.

Unlike server/tests/, this location can be used for integration tests that involve multiple ROBLOXAI components.

Current status: Only empty subdirectories are shown.
tests/fixtures/
Primary goal: Store reusable test fixtures, such as sample assistant responses, action proposals, serialized Roblox hierarchies, mock scripts, and representative project-memory documents.

Status: Empty.

Recommended rule: Use synthetic test data instead of placing private production project data into fixtures.
tests/integration/
Primary goal: Verify boundaries between components.

Important integration scenarios include Studio plugin to Python API communication, chat with persisted context, action approval followed by execution, and result reporting.

Status: Empty.

Architectural priority: High, because integration is the least verified part of the current system.
tests/model-evaluation/
Primary goal: Evaluate the quality and reliability of configured AI models for Roblox-related tasks.

Evaluation should measure more than raw generation speed. Relevant criteria include Luau correctness, instruction adherence, schema compliance, ability to preserve existing code, and refusal to invent tool results.

Status: Empty.

Important consideration: Model evaluation should use repeatable prompts and scoring methods. A faster model is not necessarily a better Roblox development assistant.
tests/unit/
Primary goal: Hold general unit tests shared across components or not naturally owned by the Python backend's dedicated test directory.

Status: Empty.

Recommended organization: Define whether backend-specific unit tests should remain in server/tests/ or move here, and avoid maintaining duplicate suites.

28. Future Architecture & Planned Additions
The existing directory structure provides a reasonable foundation, but there are several important responsibilities that either lack a clearly identifiable implementation or are not yet supported by demonstrated tests.

The following are proposed additions, not claims that their functionality is entirely absent. Before creating one, inspect the corresponding existing module to avoid duplicating functionality.
28.1 Project Context and Structured Memory

server/app/projects/memory_schema.py
High priority
Purpose: Define and validate a versioned project-memory structure containing confirmed decisions, proposals, architecture, implementation status, constraints, unresolved questions, and future plans.

Integration: ProjectMemoryStore continues storing the serialized document. ChatService and ContextManager consume a formatted view of its approved contents. Legacy plain-text memory remains readable.

Key rule: Model-generated suggestions must never become confirmed project decisions without approval.




server/app/projects/memory_migration.py

Purpose: Migrate older memory formats to supported schema versions without data loss.

Integration: Works with the memory schema and store. A migration should produce a reviewed candidate or perform a strictly lossless format upgrade, depending on the migration type.

Key rule: Never infer additional approved project decisions from a short legacy entry such as neon.




server/app/assistant/context_budget.py

Purpose: Calculate request-token budgets, reserve output capacity, prioritize relevant inputs, and prevent requests from exceeding model limits.

Integration: Used by context_manager.py before invoking an LLM provider.

Key rule: Account for system instructions, conversation history, project memory, Studio context, and the desired output budget separately.




server/app/storage/migrations/

Purpose: Introduce explicit versioned SQLite migrations.

Integration: Called during backend startup before normal storage operations begin.

Key rule: Preserve existing conversations and project memory; never replace the live database as part of routine setup.



28.2 Reliable Action Execution
This is the most important area to verify before allowing ROBLOXAI to modify real projects.
AI proposes an action


ActionValidator checks the payload


Proposal is frozen and stored


User reviews the exact change and approves


Studio executes the authorized action


Execution result is verified and recorded


The proposed additional modules are:
Proposed location	Detailed responsibility and integration
server/app/services/action_execution_service.py	Coordinates approved execution requests, checks authorization again immediately before dispatch, handles results and retries safely, and records whether the action actually succeeded. Works with ApprovalService and the tool registry.
server/app/storage/action_store.py	Persists immutable proposals, approval decisions, action identifiers, and execution outcomes. Supports auditing and prevents authorization state from being lost on restart.
server/app/assistant/change_planner.py	Translates an approved development plan into precise file- or instance-level change proposals. It must not execute changes directly.
server/app/services/change_preview_service.py	Generates accurate before/after previews for source edits and property changes, using the actual captured state rather than the LLM's description.
studio-plugin/src/Studio/ActionExecutor.lua	Central Studio-side dispatcher for permitted actions, if InstanceEditor and other adapters do not already provide this responsibility. It checks action identity and authorization before invoking the appropriate editor.
studio-plugin/src/Studio/ChangeHistoryAdapter.lua	Coordinates undo waypoints or recordings through supported Studio change-history APIs, so authorized edits can be reversed where possible.
studio-plugin/src/Studio/ScriptEditor.lua	Applies approved source patches, handles conflict detection, and verifies modified source. It should be separated from read-only ScriptReader functionality.

A model returning success: true must never be sufficient proof of successful execution. Success must come from the trusted Studio operation result.
28.3 Plugin-to-Backend Communication
The hierarchy has an HTTP client and backend routes, but it does not identify a complete mechanism for delivering asynchronous actions and results.

Recommended additions:
server/app/services/studio_connection_service.py
Purpose: Track live Studio sessions, project identity, supported plugin capabilities, and connection health.

It should know whether the Studio side is available to service a requested operation without assuming the backend can directly manipulate an editor process.

Integration: Session routes, action execution service, and plugin backend client.
server/app/services/action_dispatch_service.py
Purpose: Coordinate pending Studio operations and correlate execution results with their original requests.

A straightforward first implementation can use a controlled request/poll/result workflow. A more advanced event transport can be added later if needed.

Integration: Action execution service, action API, and BackendClient.lua.
studio-plugin/src/Client/ConnectionController.lua
Purpose: Maintain the current backend connection state and show meaningful connection diagnostics in the UI.

Integration: BackendClient.lua, MainPanel.lua, and SettingsPanel.lua.

This controller should distinguish disconnected, connecting, ready, and degraded states rather than reporting success simply because a network request was attempted.
28.4 Automated Testing and Verification
tests/integration/test_chat_api.py

Verifies real HTTP chat requests against a test backend using fake inference responses. Ensures the route correctly handles invalid inputs, conversation IDs, and backend failures.

tests/integration/test_action_approval_flow.py

Verifies that unapproved, rejected, stale, tampered-with, or previously executed proposals cannot be executed.

tests/integration/test_project_memory_migration.py

Tests legacy memory reading, conversion candidates, approved writes, failed migrations, and preservation of the original record.

server/tests/test_context_budget.py

Exercises prompt construction under multiple context and generation limits, including oversized script contents and long project histories.

cpp-engine/tests/CMakeLists.txt

Registers native test targets with CTest, subject to the chosen C++ test framework.

cpp-engine/tests/EngineTests.cpp

Tests native engine lifecycle, provider selection, error handling, configuration validation, and shutdown behavior using mock providers.

tests/model-evaluation/roblox_luau_cases.json

Contains evaluation cases covering Roblox Lua/Luau coding requests, debugging, architecture, API correctness, and action safety.

This evaluation dataset should include expected criteria, not just reference responses.

For the Studio plugin, a further proposed location is studio-plugin/tests/, containing Luau tests for serialization, controller state, action decoding, and proposal approval state. The exact test runner and file naming should follow the chosen Luau test infrastructure.
28.5 Security and Reliability
server/app/core/security.py
Purpose: Centralize authorization and transport security rules, including trusted client identity, action limits, and protection against unauthorized requests.

The default localhost binding helps limit network exposure, but it does not by itself authenticate callers or authorize edits.

Integration: API routes, action execution service, and session handling.
server/app/services/audit_service.py
Purpose: Record who approved an action, what changed, which project was affected, and whether execution succeeded.

Integration: Approval service, action store, and structured logging.

This should preserve useful accountability without indiscriminately logging entire private scripts or secrets.
server/app/core/error_codes.py
Purpose: Establish stable machine-readable error identifiers shared across the backend and plugin.

For example, the UI should be able to distinguish an offline model from a missing approval or a stale Studio instance.

Integration: Exceptions, API error handlers, and BackendClient.lua.
studio-plugin/src/UI/ExecutionResultsPanel.lua
Purpose: Present actual execution results, including successful changes, failed operations, conflicts, and any available undo operations.

Integration: ActionExecutor.lua, ApprovalController.lua, and the existing UI.

This would eliminate ambiguity between a proposal being approved and a change being successfully applied.

29. Architectural Issues and Risks
These are the highest-value findings from the hierarchy and the behavior previously demonstrated.
Priority	Finding	Assessment
Critical	End-to-end Studio action authorization	Approval and action modules exist by name, but their enforcement and live execution chain are unverified.
Critical	Real Studio integration	The plugin, API, and tools are structurally present, but no full context-read → proposal → approval → edit → verification test has been demonstrated.
High	Model context management	Earlier generation-limit failures show the need for precise output budgeting and a defined incomplete-response policy.
High	Project-memory semantics	Plain-text memory works, but approved decisions, proposals, and implementation status are not intrinsically distinguished.
High	Duplicate ownership boundaries	Context management, project persistence, and Ollama integration appear in multiple components; ownership needs to be defined.
High	Test coverage beyond chat/storage	The hierarchy contains many unverified modules with no corresponding named tests.
High	Source revision safety	No identifiable dedicated source-patching and conflict-detection component is present. Existing modules may implement this, but it is unverified.
Medium	Database migrations	SQLite works, but no dedicated migration directory appears in the tree.
Medium	Python version consistency	Generated caches show both Python 3.14 and 3.15 usage; environment reproducibility should be established.
Medium	Test hierarchy organization	test/, tests/, and server/tests/ have overlapping potential responsibilities.
Medium	Native engine integration	C++ engine sources are present, but build and Python integration results are not established.
Low	IDE and generated caches	Numerous generated files appear in the tree. Their tracking policy should be reviewed.

Priority denotes architectural risk or importance, not a claim that the corresponding implementation is defective.
30. Recommended Development Order
Rather than implementing every proposed file, I recommend finishing and validating the existing architecture in a sequence that maximizes progress while limiting regressions.
Implementation roadmap
Recommended sequence

1. Stabilize the Python core
   
   Verify current configuration, model generation, conversation persistence, and all backend unit tests. Ensure failed requests and generation limits are handled consistently.
   
   Goal: Repeatable, reliable backend baseline
2. Finish structured project memory
   
   Introduce the versioned schema, legacy compatibility, and explicit approval before memory replacement. Extend the existing store rather than rebuilding it.
   
   Goal: Reliable cross-conversation project knowledge
3. Audit and activate the HTTP API
   
   Verify route registration, payload schemas, health reporting, project selection, and session behavior using integration tests.
   
   Goal: Backend usable independently of the CLI
4. Establish read-only Roblox Studio connectivity
   
   Make the plugin connect to the backend and successfully retrieve a selected script and hierarchy subtree, without permitting mutations yet.
   
   Goal: Demonstrated Studio context acquisition
5. Implement verified action approval
   
   Validate, preview, approve, execute, and verify one tightly scoped script or instance change. Add protections against stale targets and repeated execution.
   
   Goal: First safe, confirmed Studio modification
6. Expand tool capabilities
   
   Add robust script patches, instance editing, change history, testing, output diagnostics, and multi-step orchestration.
   
   Goal: General-purpose Roblox development workflows
7. Integrate the optional C++ engine
   
   After the Python implementation has stable provider contracts and integration tests, benchmark the native alternative and adopt it only where there is a measurable benefit.
   
   Goal: Improved performance without architectural duplication


31. Final Assessment
The most important conclusion is that ROBLOXAI already has the foundations of a real development-assistant platform, but the filesystem hierarchy alone does not establish the completion of the full system.

The most credible working area, based on previously shared source and test results, is:
- Python-to-Ollama communication.
- Basic conversation lifecycle.
- SQLite conversation persistence.
- Plain-text project-memory persistence.
- Local chat CLI testing.
The areas that need source inspection and end-to-end verification are:
- HTTP API integration.
- Studio plugin initialization and backend connectivity.
- Studio hierarchy and script access.
- Model-generated action validation.
- User approval enforcement.
- Safe script and instance modification.
- Studio execution-result verification.
- Native C++ inference integration.
For completeness, the full paths of the three IDE schema-cache files listed earlier are:
- .idea/dataSources/8cf76dd4-8d77-49aa-b299-0a8fb96f7680/storage_v2/_src_/schema/main.uQUzAA.meta
- .idea/dataSources/cef49a01-ebb6-4a6c-b28e-ec43e6cd3940/storage_v2/_src_/schema/main.uQUzAA.meta
- .idea/dataSources/d71f1231-8adb-43be-99fc-4f1f98acd69e/storage_v2/_src_/schema/main.uQUzAA.meta
Overall technical judgment: The repository has a promising separation of concerns, especially between inference, assistant coordination, storage, tools, and Studio-side adapters. The immediate objective should not be adding more modules indiscriminately. It should be validating the responsibilities and connections of the modules already present, then filling specific demonstrated gaps.

This completes the audit of every file and directory listed in the supplied tree. It is a hierarchy-based architectural audit with partial historical code verification, not a source-level certification of every implementation. A fully conclusive status audit would require the current source files and execution tests for each subsystem.