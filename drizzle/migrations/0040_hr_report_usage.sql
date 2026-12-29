-- Selvantra HRMS — who uses which report: one row each time an administrator or reporting manager opens a report
-- (at most once per app session per report and pay cycle) or downloads its file. Written by the app; read by
-- administrators only. Safe to run more than once.
CREATE TABLE IF NOT EXISTS public.hr_report_usage (
  id bigserial PRIMARY KEY,
  report text NOT NULL,
  action text NOT NULL CHECK (action IN ('open', 'download')),
  user_email text NOT NULL DEFAULT lower(coalesce(auth.jwt() ->> 'email', '')),
  user_name text,
  role text,
  cycle_key text,
  scope text,
  staff_count int,
  file_name text,
  used_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS hr_report_usage_used_at ON public.hr_report_usage (used_at DESC);
ALTER TABLE public.hr_report_usage ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.hr_report_usage FROM anon;
GRANT SELECT, INSERT ON public.hr_report_usage TO authenticated;
GRANT USAGE ON SEQUENCE public.hr_report_usage_id_seq TO authenticated;

-- write: administrators and reporting managers, only as themselves
DROP POLICY IF EXISTS hr_report_usage_insert ON public.hr_report_usage;
CREATE POLICY hr_report_usage_insert ON public.hr_report_usage FOR INSERT TO authenticated
  WITH CHECK (
    user_email = lower(coalesce(auth.jwt() ->> 'email', ''))
    AND (public.hr_is_admin(auth.uid())
         OR EXISTS (SELECT 1 FROM public.hr_staff s WHERE s.user_id = auth.uid() AND s.active AND s.role = 'Manager')));

-- read: administrators only
DROP POLICY IF EXISTS hr_report_usage_select ON public.hr_report_usage;
CREATE POLICY hr_report_usage_select ON public.hr_report_usage FOR SELECT TO authenticated
  USING (public.hr_is_admin(auth.uid()));
