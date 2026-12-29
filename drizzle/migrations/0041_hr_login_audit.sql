-- Selvantra HRMS — Login & usage report (administrators only).
--  • hr_login_log: one row per sign-in (= an auth session), written by triggers on auth.sessions — when it started,
--    when it was last active (each token refresh while the app is in use), when it was signed out, the device
--    (browser text) and IP. Sessions that already existed are copied in once.
--  • hr_screen_use: which screens each person used, per day (count + first/last time), via hr_log_screen().
--  • hr_login_report(from, to): administrators only — sign-ins with name, staff code, role, unit, department.
-- Nobody but administrators reads these; people only add their own screen use. Safe to run more than once.
CREATE TABLE IF NOT EXISTS public.hr_login_log (
  session_id uuid PRIMARY KEY,
  user_id uuid NOT NULL,
  email text,
  signed_in_at timestamptz NOT NULL,
  last_active_at timestamptz,
  signed_out_at timestamptz,
  user_agent text,
  ip text
);
CREATE INDEX IF NOT EXISTS hr_login_log_in ON public.hr_login_log (signed_in_at DESC);
CREATE INDEX IF NOT EXISTS hr_login_log_user ON public.hr_login_log (user_id, signed_in_at DESC);
ALTER TABLE public.hr_login_log ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.hr_login_log FROM anon, authenticated;

CREATE OR REPLACE FUNCTION public.hr_session_logged() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path TO 'public', 'auth' AS $$
BEGIN
  BEGIN
    IF TG_OP = 'INSERT' THEN
      INSERT INTO public.hr_login_log (session_id, user_id, email, signed_in_at, last_active_at, user_agent, ip)
      VALUES (NEW.id, NEW.user_id, (SELECT lower(email) FROM auth.users WHERE id = NEW.user_id), NEW.created_at, NEW.created_at, NEW.user_agent, host(NEW.ip))
      ON CONFLICT (session_id) DO NOTHING;
    ELSIF TG_OP = 'UPDATE' THEN
      UPDATE public.hr_login_log SET last_active_at = greatest(last_active_at, coalesce(NEW.refreshed_at AT TIME ZONE 'UTC', NEW.updated_at), NEW.updated_at),
        user_agent = coalesce(NEW.user_agent, user_agent)
      WHERE session_id = NEW.id;
    ELSE
      UPDATE public.hr_login_log SET signed_out_at = now() WHERE session_id = OLD.id AND signed_out_at IS NULL;
    END IF;
  EXCEPTION WHEN others THEN NULL; -- never block a sign-in
  END;
  RETURN NULL;
END $$;
DROP TRIGGER IF EXISTS hr_session_logged ON auth.sessions;
CREATE TRIGGER hr_session_logged AFTER INSERT OR UPDATE OR DELETE ON auth.sessions
  FOR EACH ROW EXECUTE FUNCTION public.hr_session_logged();

INSERT INTO public.hr_login_log (session_id, user_id, email, signed_in_at, last_active_at, user_agent, ip)
SELECT s.id, s.user_id, lower(u.email), s.created_at, greatest(s.updated_at, s.refreshed_at AT TIME ZONE 'UTC', s.created_at), s.user_agent, host(s.ip)
FROM auth.sessions s JOIN auth.users u ON u.id = s.user_id
ON CONFLICT (session_id) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.hr_screen_use (
  user_id uuid NOT NULL,
  day date NOT NULL,
  screen text NOT NULL,
  uses int NOT NULL DEFAULT 1,
  first_at timestamptz NOT NULL DEFAULT now(),
  last_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, day, screen)
);
ALTER TABLE public.hr_screen_use ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.hr_screen_use FROM anon, authenticated;

-- the app records a screen being opened (signed-in people, as themselves; India day)
CREATE OR REPLACE FUNCTION public.hr_log_screen(_screen text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path TO 'public' AS $$
  INSERT INTO public.hr_screen_use (user_id, day, screen)
  SELECT auth.uid(), (now() AT TIME ZONE 'Asia/Kolkata')::date, left(_screen, 60)
  WHERE auth.uid() IS NOT NULL AND coalesce(_screen, '') <> ''
  ON CONFLICT (user_id, day, screen) DO UPDATE SET uses = hr_screen_use.uses + 1, last_at = now();
$$;
REVOKE ALL ON FUNCTION public.hr_log_screen(text) FROM anon;
GRANT EXECUTE ON FUNCTION public.hr_log_screen(text) TO authenticated;

-- administrators only: everyone with a sign-in account (staff, managers, administrators), their sign-ins and screens in the range
CREATE OR REPLACE FUNCTION public.hr_login_report(_from date, _to date) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path TO 'public', 'auth' AS $$
DECLARE lo timestamptz := (_from::timestamp AT TIME ZONE 'Asia/Kolkata'); hi timestamptz := ((_to + 1)::timestamp AT TIME ZONE 'Asia/Kolkata');
BEGIN
  IF NOT public.hr_is_admin(auth.uid()) THEN RAISE EXCEPTION 'administrators only'; END IF;
  RETURN jsonb_build_object(
    'people', (SELECT coalesce(jsonb_agg(p ORDER BY p->>'name'), '[]'::jsonb) FROM (
      SELECT jsonb_build_object('userId', u.id, 'email', lower(u.email), 'empNo', s.emp_no, 'name', coalesce(s.name, u.raw_user_meta_data->>'full_name', u.email),
        'role', CASE WHEN public.hr_is_admin(u.id) THEN 'Administrator' WHEN s.role = 'Manager' THEN 'Reporting manager' ELSE 'Staff' END,
        'unit', s.unit_code, 'department', s.department_code, 'active', coalesce(s.active, true),
        'lastSignIn', u.last_sign_in_at, 'created', u.created_at) p
      FROM auth.users u LEFT JOIN public.hr_staff s ON s.user_id = u.id
      WHERE s.user_id IS NOT NULL OR public.hr_is_admin(u.id)) x),
    'logins', (SELECT coalesce(jsonb_agg(jsonb_build_object('userId', l.user_id, 'in', l.signed_in_at, 'lastActive', l.last_active_at, 'out', l.signed_out_at,
        'agent', l.user_agent, 'ip', l.ip) ORDER BY l.signed_in_at DESC), '[]'::jsonb)
      FROM public.hr_login_log l WHERE l.signed_in_at < hi AND coalesce(l.last_active_at, l.signed_in_at) >= lo),
    'screens', (SELECT coalesce(jsonb_agg(jsonb_build_object('userId', c.user_id, 'day', c.day, 'screen', c.screen, 'uses', c.uses, 'first', c.first_at, 'last', c.last_at)), '[]'::jsonb)
      FROM public.hr_screen_use c WHERE c.day BETWEEN _from AND _to));
END $$;
REVOKE ALL ON FUNCTION public.hr_login_report(date, date) FROM anon;
GRANT EXECUTE ON FUNCTION public.hr_login_report(date, date) TO authenticated;
