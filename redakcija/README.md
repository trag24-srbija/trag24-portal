# TRAG 24 Redakcija

Use a dedicated Supabase project. Run schema.sql once in its SQL editor.
Set the Auth Site URL to the portal and allow these email redirect URLs.

- https://www.trag24.rs/redakcija/
- https://www.trag24.rs/redakcija/?panel

Enable the email provider and confirm that the invitation and magic link templates
use the generated Auth link. Configure production SMTP and review the Auth rate
limits before launch. Invite the editor from Authentication > Users, then insert
the invited user's UUID into public.trag24_editors using the SQL editor.

In config.js set only the project URL and the publishable key. Verify the form
with a reader account and the panel with an editor account. Include a revision,
a resubmission, review, feed visibility and a check that a second reader cannot
read the original row. Use test content in the separate project before launch.

Authors are tracked by their verified account. Editors can record one of the
highest-scoring authors for a completed Serbian calendar month. The choice is
recorded in the panel. The offer and honorarium are handled by the editor.
