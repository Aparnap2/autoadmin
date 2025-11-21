# AutoAdmin Development TODO

## Phase 1: Core Infrastructure ✅
- [x] FastAPI app setup
- [x] Configuration management
- [x] Database schema and client
- [x] Webhook endpoints structure
- [x] Basic routing

## Phase 2: Dispatcher Agent ✅
- [x] LangGraph state machine
- [x] Intent classification (NEW_JOB, RESCHEDULE, INVOICE, SPAM)
- [x] LLM-based routing
- [x] Agent selection logic

## Phase 3: Bookkeeper Agent ✅
- [x] PDF text extraction
- [x] LLM-based invoice data extraction
- [x] Fallback regex extraction
- [x] Database insertion
- [x] SMS notification to owner
- [x] Error handling

## Phase 4: Receptionist Agent ✅
- [x] Conversation state management
- [x] Lead qualification
- [x] Calendar integration
- [x] Slot availability checking
- [x] Appointment booking
- [x] SMS responses

## Phase 5: Testing & Refinement 🔄
- [ ] Unit tests for each agent
- [ ] Integration tests for workflows
- [ ] Test with real Twilio webhooks
- [ ] Test invoice processing with sample PDFs
- [ ] Test calendar booking flow
- [ ] Load testing

## Phase 6: Voice Implementation 🚧
- [ ] Integrate Vapi.ai or Deepgram
- [ ] WebSocket handler for voice streams
- [ ] Real-time STT (Speech-to-Text)
- [ ] Real-time TTS (Text-to-Speech)
- [ ] Voice conversation state management
- [ ] Interrupt handling
- [ ] Sub-800ms latency optimization

## Phase 7: Email Integration 🚧
- [ ] Gmail API setup
- [ ] Gmail push notification watch
- [ ] Email parsing
- [ ] Attachment download
- [ ] Filter for bills@ alias
- [ ] Auto-categorization (invoice vs spam)

## Phase 8: Production Hardening 📋
- [ ] Error tracking (Sentry)
- [ ] Logging improvements
- [ ] Rate limiting
- [ ] Request validation
- [ ] Security headers
- [ ] Twilio signature verification
- [ ] Database connection pooling
- [ ] Retry logic for failed operations

## Phase 9: Advanced Features 🔮
- [ ] Multi-tenant support
- [ ] Conversation memory/context
- [ ] Customer history lookup
- [ ] Recurring appointments
- [ ] Payment processing integration
- [ ] Analytics dashboard (Airtable/Supabase)
- [ ] Owner SMS commands (CANCEL, RESCHEDULE, etc.)
- [ ] Automated follow-ups
- [ ] Review requests after job completion

## Known Issues & Limitations

### Current Limitations:
1. **Voice**: Basic IVR only, no real-time AI conversation
2. **Email**: Webhook structure ready, but Gmail API not integrated
3. **State**: No persistent conversation state (add Redis later)
4. **Multi-turn**: Receptionist handles single-turn conversations only
5. **Calendar**: Assumes simple 2-hour slots, no complex scheduling
6. **OCR**: Basic PDF text extraction, may fail on image-based PDFs

### Technical Debt:
- Add proper async database client (currently using sync Supabase client)
- Implement conversation state persistence
- Add proper error recovery
- Implement webhook signature verification
- Add request rate limiting
- Improve LLM prompt engineering
- Add structured output validation

## Quick Wins (Low-hanging fruit):
- [ ] Add Twilio signature verification
- [ ] Implement basic rate limiting
- [ ] Add structured logging
- [ ] Create health check for external services
- [ ] Add retry logic for LLM calls
- [ ] Implement conversation timeout handling
- [ ] Add basic analytics tracking

## Performance Optimizations:
- [ ] Cache calendar availability
- [ ] Batch database operations
- [ ] Implement connection pooling
- [ ] Add Redis for session state
- [ ] Optimize LLM prompts for speed
- [ ] Implement streaming responses

## Documentation Needed:
- [ ] API documentation
- [ ] Agent workflow diagrams
- [ ] Setup guide for first customer
- [ ] Troubleshooting guide
- [ ] SMS command reference
- [ ] Webhook testing guide
