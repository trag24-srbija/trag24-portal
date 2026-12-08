import { makeHandler } from './handler.mjs';
Deno.serve(makeHandler({base: Deno.env.get('SUPABASE_URL'), serviceKey: Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')}));
