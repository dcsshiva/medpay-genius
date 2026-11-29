-- Selvantra HRMS — reporting managers get the bell too: a manager (hr_is_manager) reads and marks read / done the
-- notifications addressed to their own sign-in (<code>@staff.westmed.local). Only administrators send. Safe to run again.
DROP POLICY IF EXISTS "hr notifications own" ON public.hr_notifications;
CREATE POLICY "hr notifications own" ON public.hr_notifications FOR SELECT TO authenticated
  USING ((public.hr_is_admin(auth.uid()) OR public.hr_is_manager(auth.uid()))
         AND lower(recipient_email) = lower(COALESCE(auth.jwt() ->> 'email', '')));
DROP POLICY IF EXISTS "hr notifications own update" ON public.hr_notifications;
CREATE POLICY "hr notifications own update" ON public.hr_notifications FOR UPDATE TO authenticated
  USING ((public.hr_is_admin(auth.uid()) OR public.hr_is_manager(auth.uid()))
         AND lower(recipient_email) = lower(COALESCE(auth.jwt() ->> 'email', '')))
  WITH CHECK ((public.hr_is_admin(auth.uid()) OR public.hr_is_manager(auth.uid()))
         AND lower(recipient_email) = lower(COALESCE(auth.jwt() ->> 'email', '')));
