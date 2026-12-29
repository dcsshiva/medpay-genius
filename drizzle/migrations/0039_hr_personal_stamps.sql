-- Selvantra HRMS — fewer server calls for staff and reporting managers: "last changed" stamps per person.
--  • hr_emp_stamps (who, kind, changed_at): who = a staff code, '@top', a sign-in email (notifications) or '*'
--    (payroll, which every staff member's payslip depends on). Kept up to date by row triggers on the tables the
--    app loads per person; the app reads them with one call (hr_my_stamps) and reuses the copy on the device
--    for every kind that did not change (src/hrms/personalCache.js).
--  • Not readable directly (no grants): only through hr_my_stamps, which returns the latest stamp per kind over
--    the caller's own data — staff: themselves; reporting managers: themselves + the staff who report to them;
--    administrators: everything.
-- Safe to run more than once.
CREATE TABLE IF NOT EXISTS public.hr_emp_stamps (
  who text NOT NULL,
  kind text NOT NULL,
  changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (who, kind)
);
ALTER TABLE public.hr_emp_stamps ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.hr_emp_stamps FROM anon, authenticated;

-- row trigger: TG_ARGV[0] = kind, TG_ARGV[1..] = the columns naming whose data changed ('*' = everyone)
CREATE OR REPLACE FUNCTION public.hr_stamp_row() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path TO 'public' AS $$
DECLARE i int; v text; rec jsonb;
BEGIN
  FOR i IN 1 .. TG_NARGS - 1 LOOP
    FOREACH rec IN ARRAY ARRAY[CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END, CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END] LOOP
      IF rec IS NULL THEN CONTINUE; END IF;
      v := CASE WHEN TG_ARGV[i] = '*' THEN '*' ELSE lower(nullif(rec ->> TG_ARGV[i], '')) END;
      IF v IS NULL THEN CONTINUE; END IF;
      INSERT INTO public.hr_emp_stamps (who, kind, changed_at) VALUES (v, TG_ARGV[0], clock_timestamp())
        ON CONFLICT (who, kind) DO UPDATE SET changed_at = excluded.changed_at;
    END LOOP;
  END LOOP;
  RETURN NULL;
END $$;

DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT * FROM (VALUES
      ('hr_staff', 'staff', ARRAY['emp_no']),
      ('hr_attendance', 'attendance', ARRAY['emp_no']),
      ('hr_roster', 'roster', ARRAY['emp_no']),
      ('hr_leaves', 'leaves', ARRAY['emp_no', 'reporting_manager', 'alt_emp_no']),
      ('hr_tasks', 'tasks', ARRAY['assigned_to', 'assigned_by']),
      ('hr_comp_off', 'compoff', ARRAY['emp_no']),
      ('hr_weekly_off', 'weeklyoff', ARRAY['emp_no']),
      ('hr_notifications', 'notifications', ARRAY['recipient_email']),
      ('hr_payroll_runs', 'payroll', ARRAY['*']),
      ('hr_payslips', 'payroll', ARRAY['*'])) AS v(tbl, kind, cols) LOOP
    IF to_regclass('public.' || t.tbl) IS NULL THEN CONTINUE; END IF;
    EXECUTE format('DROP TRIGGER IF EXISTS hr_stamp_%s ON public.%I', t.tbl, t.tbl);
    EXECUTE format('CREATE TRIGGER hr_stamp_%s AFTER INSERT OR UPDATE OR DELETE ON public.%I FOR EACH ROW EXECUTE FUNCTION public.hr_stamp_row(%L, %s)',
      t.tbl, t.tbl, t.kind, (SELECT string_agg(quote_literal(c), ', ') FROM unnest(t.cols) c));
  END LOOP;
END $$;

-- starting stamps for data that already exists (a device copy from before this migration is never reused)
INSERT INTO public.hr_emp_stamps (who, kind)
SELECT DISTINCT lower(w), k FROM (
  SELECT emp_no w, 'staff' k FROM public.hr_staff
  UNION SELECT emp_no, 'attendance' FROM public.hr_attendance
  UNION SELECT emp_no, 'roster' FROM public.hr_roster
  UNION SELECT emp_no, 'leaves' FROM public.hr_leaves UNION SELECT reporting_manager, 'leaves' FROM public.hr_leaves UNION SELECT alt_emp_no, 'leaves' FROM public.hr_leaves
  UNION SELECT assigned_to, 'tasks' FROM public.hr_tasks UNION SELECT assigned_by, 'tasks' FROM public.hr_tasks
  UNION SELECT emp_no, 'compoff' FROM public.hr_comp_off
  UNION SELECT emp_no, 'weeklyoff' FROM public.hr_weekly_off
  UNION SELECT recipient_email, 'notifications' FROM public.hr_notifications
  UNION SELECT '*', 'payroll') s WHERE nullif(w, '') IS NOT NULL
ON CONFLICT (who, kind) DO UPDATE SET changed_at = clock_timestamp();

-- the caller's latest stamp per kind: { "attendance": "<time>", "leaves": … }
CREATE OR REPLACE FUNCTION public.hr_my_stamps() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path TO 'public' AS $$
  WITH me AS (SELECT public.hr_my_emp(auth.uid()) AS emp, lower(coalesce(auth.jwt() ->> 'email', '')) AS email,
                     public.hr_is_admin(auth.uid()) AS admin),
  mine AS (
    SELECT lower(emp) w FROM me WHERE emp IS NOT NULL
    UNION SELECT email FROM me WHERE email <> ''
    UNION SELECT '*'
    UNION SELECT lower(s.emp_no) FROM public.hr_staff s, me WHERE me.emp IS NOT NULL AND s.reporting_manager = me.emp)
  SELECT coalesce(jsonb_object_agg(kind, changed_at), '{}'::jsonb) FROM (
    SELECT kind, max(changed_at) changed_at FROM public.hr_emp_stamps, me
    WHERE me.admin OR who IN (SELECT w FROM mine) GROUP BY kind) x
$$;
REVOKE ALL ON FUNCTION public.hr_my_stamps() FROM anon;
GRANT EXECUTE ON FUNCTION public.hr_my_stamps() TO authenticated;
