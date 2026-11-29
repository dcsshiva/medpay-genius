-- Selvantra HRMS — the bell for everyone, and managers sending to their team.
--  • Every signed-in account reads and marks read / done only the notifications addressed to its own sign-in
--    email (staff and managers: <code>@staff.westmed.local).
--  • Administrators send to anyone; a reporting manager sends only to staff who report to them (hr_manages).
-- Safe to run more than once.
DROP POLICY IF EXISTS "hr notifications own" ON public.hr_notifications;
CREATE POLICY "hr notifications own" ON public.hr_notifications FOR SELECT TO authenticated
  USING (lower(recipient_email) = lower(COALESCE(auth.jwt() ->> 'email', '')));
DROP POLICY IF EXISTS "hr notifications own update" ON public.hr_notifications;
CREATE POLICY "hr notifications own update" ON public.hr_notifications FOR UPDATE TO authenticated
  USING (lower(recipient_email) = lower(COALESCE(auth.jwt() ->> 'email', '')))
  WITH CHECK (lower(recipient_email) = lower(COALESCE(auth.jwt() ->> 'email', '')));
DROP POLICY IF EXISTS "hr notifications send" ON public.hr_notifications;
CREATE POLICY "hr notifications send" ON public.hr_notifications FOR INSERT TO authenticated
  WITH CHECK (public.hr_is_admin(auth.uid())
    OR EXISTS (SELECT 1 FROM public.hr_staff r
               WHERE lower(r.emp_no) || '@staff.westmed.local' = lower(recipient_email)
                 AND r.active AND public.hr_manages(auth.uid(), r.emp_no)));
