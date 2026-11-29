-- Selvantra HRMS — half-day leave and comp-off (28 Nov 2026 list, items 8 and 9).
--  • hr_leaves.type 'HD' = half-day leave (General Shift staff only — checked by the app): hr_leaves.half
--    'first' | 'second'. Approval does not change attendance; payroll takes ½ CL for the day (½ day loss of
--    pay when no CL is left) and, for the first half, counts lateness from the middle of the shift.
--  • hr_leaves.type 'CO' = comp-off leave: approval marks the day 'CO' in attendance (paid, does not use CL),
--    and it uses comp-off days earned in hr_comp_off.
--  • hr_comp_off: comp-off days earned — 'double' (a double shift taken as comp-off instead of extra pay),
--    'holiday' (worked on a declared holiday) or 'grant' (given by HR, e.g. for pending leave). Each expires
--    60 days after it was earned (expires_on). Balance rules: src/hrms/compOff.js.
--    RLS: administrators and the staff member's reporting manager add / remove (hr_manages); staff read their own.
-- Safe to run more than once.
ALTER TABLE public.hr_leaves DROP CONSTRAINT IF EXISTS hr_leaves_type_check;
ALTER TABLE public.hr_leaves ADD CONSTRAINT hr_leaves_type_check CHECK (type = ANY (ARRAY['CL','Permission','AL','WO','HD','CO']));
ALTER TABLE public.hr_leaves ADD COLUMN IF NOT EXISTS half text;
ALTER TABLE public.hr_leaves DROP CONSTRAINT IF EXISTS hr_leaves_half_check;
ALTER TABLE public.hr_leaves ADD CONSTRAINT hr_leaves_half_check CHECK (half IS NULL OR half IN ('first','second'));

ALTER TABLE public.hr_attendance DROP CONSTRAINT IF EXISTS hr_attendance_status_check;
ALTER TABLE public.hr_attendance ADD CONSTRAINT hr_attendance_status_check CHECK (status = ANY (ARRAY['P','A','WO','CL','H','AL','CO']));

CREATE TABLE IF NOT EXISTS public.hr_comp_off (
  id bigserial PRIMARY KEY,
  emp_no text NOT NULL,
  earned_on date NOT NULL,
  kind text NOT NULL CHECK (kind IN ('double','holiday','grant')),
  days numeric NOT NULL DEFAULT 1 CHECK (days > 0 AND days <= 5),
  reason text NOT NULL DEFAULT '',
  expires_on date NOT NULL,
  created_by text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS hr_comp_off_emp ON public.hr_comp_off (emp_no, earned_on);
-- one double-shift / holiday comp-off per staff member per day
CREATE UNIQUE INDEX IF NOT EXISTS hr_comp_off_once ON public.hr_comp_off (emp_no, earned_on, kind) WHERE kind <> 'grant';
ALTER TABLE public.hr_comp_off ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "hr comp off read" ON public.hr_comp_off;
CREATE POLICY "hr comp off read" ON public.hr_comp_off FOR SELECT TO authenticated
  USING (public.hr_manages(auth.uid(), emp_no) OR emp_no = public.hr_my_emp(auth.uid()));
DROP POLICY IF EXISTS "hr comp off manage" ON public.hr_comp_off;
CREATE POLICY "hr comp off manage" ON public.hr_comp_off FOR ALL TO authenticated
  USING (public.hr_manages(auth.uid(), emp_no)) WITH CHECK (public.hr_manages(auth.uid(), emp_no));
REVOKE ALL ON public.hr_comp_off FROM anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.hr_comp_off TO authenticated;
GRANT USAGE, SELECT ON SEQUENCE public.hr_comp_off_id_seq TO authenticated;
