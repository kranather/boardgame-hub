> **OBSOLETO — archiviato il 2026-11-23 (task D0).** Basato sulla prima versione del progetto (MongoDB, Docker Compose, Supervisor), non sul codice attuale (PostgreSQL, Drone, systemd).
> PRD iniziale, nato dagli auto-commit dell'ambiente Emergent (ex `memory/PRD.md`). Il PRD aggiornato sarà `docs/PRD.md` (task D5).

# BoardGame Hub - Product Requirements Document

## Overview
Board Game Organizer application for scheduling game nights with friends.

## Original Problem Statement
Application to organize board game sessions among friends, with play groups, real-life events, date/game voting, and advanced game collection management.

## Architecture
- **Backend**: FastAPI (Python) with MongoDB
- **Frontend**: React with Tailwind CSS, Shadcn UI components
- **Database**: MongoDB (users, playgroups, gamesessions, boardgames, notifications)
- **Auth**: JWT-based authentication with email/password
- **Theme**: Dark mode "Midnight Strategy" with Indigo accent (#6366F1)

## User Personas
1. **Group Organizer**: Creates play groups, schedules sessions, invites members
2. **Casual Gamer**: Joins groups, votes on sessions, manages personal library
3. **Collector**: Maintains large board game library, imports from BGG

## Core Requirements (Static)
- [x] User authentication (email/password, JWT)
- [x] User profile management (display name, avatar, settings)
- [x] PlayGroup creation and management
- [x] Member invitation via unique codes
- [x] Role-based permissions (Admin/Member)
- [x] GameSession creation wizard
- [x] Date selection (fixed or poll)
- [x] Game selection (fixed or poll)
- [x] Voting system for polls
- [x] Session status workflow (proposed → voting → closed → cancelled)
- [x] BoardGame library management
- [x] Manual game entry
- [x] BoardGameGeek import integration
- [x] In-app notifications
- [x] Dark theme default

## What's Been Implemented (January 2025)

### Backend APIs
- `/api/auth/*` - Registration, login, profile
- `/api/users/*` - User management
- `/api/playgroups/*` - Group CRUD, invitations, member management
- `/api/gamesessions/*` - Session CRUD, voting, status transitions
- `/api/boardgames/*` - Game CRUD, filtering
- `/api/library/*` - User library management
- `/api/bgg/*` - BoardGameGeek search and import
- `/api/notifications/*` - Notification management

### Frontend Pages
- Landing Page - Marketing page with features
- Auth Page - Login/Register with tabs
- Dashboard - Overview with stats, sessions, groups
- PlayGroups - List and detail views
- GameSessions - List, detail, and create wizard
- Library - Game collection with filters
- Settings - User preferences

### Features
- Full auth flow with JWT
- PlayGroup creation and invitation system
- GameSession creation wizard (4 steps)
- Date and game polls with voting
- Manual game addition
- BGG import (limited by external API access)
- Real-time notifications
- Responsive design
- Dark theme

## Known Limitations
- **BGG API**: External API returns 401 from container environment. Manual game entry works.
- **Email Notifications**: MOCKED - logged to backend console
- **OAuth**: Google/Facebook OAuth structure present but requires API keys configuration

## Prioritized Backlog

### P0 - Critical (Done)
- [x] User authentication
- [x] PlayGroup management
- [x] GameSession workflow
- [x] BoardGame library

### P1 - Important
- [ ] OAuth integration (Google, Facebook)
- [ ] Email notifications (SendGrid/Resend integration)
- [x] Game deduplication logic
- [x] BGG collection bulk import
- [ ] Best player count filtering in session creation

### P2 - Nice to Have
- [ ] Session history with scores
- [ ] WhatsApp invitation links
- [ ] Light theme support
- [ ] Advanced game filters (weight, genre, time)

## Next Tasks
1. Configure OAuth credentials for Google/Facebook login
2. Integrate email service for real notifications
3. Add session scoring and history features
4. Implement advanced game filters in session creation
5. Add game deduplication when importing from BGG

## Technical Debt
- BGG API needs proxy or alternate access method
- OAuth requires redirect URL configuration
- Add rate limiting to public endpoints
- Add input validation for all forms
