import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, Eye, ExternalLink, Link2, Plug, RefreshCw, Save, Send, Settings2, XCircle } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Dialog } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import { ErrorNote } from "../components/ui/error";
import { Skeleton } from "../components/ui/skeleton";
import { Toggle } from "../features/admin/Toggle";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { roleLabel } from "../lib/roles";
import {
  INTEGRATIONS_KEY,
  listIntegrations,
  sendTestPost,
  testIntegration,
  updateIntegration,
  type IntegrationPlatform,
  type IntegrationTestResult,
  type SocialIntegration,
  type TestPostResult,
} from "../features/integrations/api";
import { SETTINGS_KEY } from "../features/admin/api";
import { MODE, SETUP, type SetupField } from "../features/integrations/setup";

export function Integrations() {
  const { user } = useAuth();
  const isManager = user?.role === "manager";
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const query = useQuery({ queryKey: INTEGRATIONS_KEY, queryFn: listIntegrations });
  const [activePlatform, setActivePlatform] = useState<IntegrationPlatform | null>(null);
  const [testResults, setTestResults] = useState<Record<string, IntegrationTestResult>>({});
  const [testPostResults, setTestPostResults] = useState<Record<string, TestPostResult>>({});
  const [oauthNotice, setOauthNotice] = useState<string | null>(null);

  // Handle OAuth-style callback via URL params or popup postMessage from external social app
  useEffect(() => {
    if (!isManager) return;
    const applyConnection = async (payload: {
      platform: IntegrationPlatform;
      handle: string;
      apiKey: string;
      endpointUrl: string;
    }) => {
      await updateIntegration(payload.platform, {
        handle: payload.handle,
        api_key: payload.apiKey,
        endpoint_url: payload.endpointUrl,
        connected: true,
      });
      const tested = await testIntegration(payload.platform);
      setTestResults((prev) => ({ ...prev, [payload.platform]: tested }));
      setOauthNotice(`Connected ${payload.platform} profile ${payload.handle}`);
      setActivePlatform(payload.platform);
      qc.invalidateQueries({ queryKey: INTEGRATIONS_KEY });
      qc.invalidateQueries({ queryKey: SETTINGS_KEY });
    };

    const platformParam = params.get("connected_platform") as IntegrationPlatform | null;
    const handleParam = params.get("handle");
    const keyParam = params.get("api_key");
    const endpointParam = params.get("endpoint_url");
    if (platformParam && handleParam && endpointParam) {
      applyConnection({
        platform: platformParam,
        handle: handleParam,
        apiKey: keyParam || "",
        endpointUrl: endpointParam,
      }).finally(() => {
        setParams({}, { replace: true });
      });
    }

    const onMessage = (event: MessageEvent) => {
      const d = event.data as {
        type?: string;
        platform?: IntegrationPlatform;
        handle?: string;
        apiKey?: string;
        endpointUrl?: string;
      } | null;
      if (d?.type === "social-oauth-connect" && d.platform && d.handle && d.endpointUrl) {
        applyConnection({
          platform: d.platform,
          handle: d.handle,
          apiKey: d.apiKey || "",
          endpointUrl: d.endpointUrl,
        });
      }
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, [isManager, params, setParams, qc]);

  const activeItem = query.data?.find((item) => item.platform === activePlatform) ?? null;

  return (
    <Layout>
      <PageHeader title="Social integrations" icon={Plug} />

      {!isManager && (
        <div role="status" className="glass mb-4 flex items-center gap-3 rounded-2xl border-2 border-tang/40 p-3 text-sm">
          <Eye className="h-5 w-5 text-tang" />
          <span>
            You're signed in as <b>{roleLabel(user?.role)}</b>. Only a Manager can connect, edit, or schedule social integrations.
          </span>
        </div>
      )}

      {oauthNotice && (
        <p className="mb-4 flex items-center gap-2 rounded-2xl border-2 border-lime/60 bg-lime-50 px-4 py-2.5 text-sm font-semibold text-lime-800 dark:text-lime">
          <CheckCircle2 className="h-4 w-4 shrink-0" /> {oauthNotice}
        </p>
      )}

      <div className="glass mb-6 rounded-3xl border-2 border-grape/30 bg-grape-50/60 p-4 text-sm">
        <p className="font-display font-bold">Where your posts go</p>
        <p className="mt-1 text-xs text-muted">
          Bluesky, Mastodon, LinkedIn, Facebook and Instagram post <b>for real</b> once you add their login. The blog
          uses the <b>simulator</b> unless you give it a webhook: a post is recorded as published but not sent anywhere. Bluesky and Mastodon
          aren't channels of their own; tick them when you publish a post to send it there too.
        </p>
      </div>

      {query.isLoading && <Skeleton className="h-64 w-full" />}
      {query.error && <ErrorNote message={errMsg(query.error)} />}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {query.data?.map((item) => (
          <ConnectorBox
            key={item.platform}
            item={item}
            readOnly={!isManager}
            onOpen={() => setActivePlatform(item.platform)}
          />
        ))}
      </div>

      <ConnectorModal
        item={activeItem}
        readOnly={!isManager}
        testResult={activeItem ? testResults[activeItem.platform] : undefined}
        testPostResult={activeItem ? testPostResults[activeItem.platform] : undefined}
        onClose={() => setActivePlatform(null)}
        onUpdated={() => {
          qc.invalidateQueries({ queryKey: INTEGRATIONS_KEY });
          qc.invalidateQueries({ queryKey: SETTINGS_KEY });
        }}
        onTested={(res) => {
          setTestResults((prev) => ({ ...prev, [res.platform]: res }));
          qc.invalidateQueries({ queryKey: INTEGRATIONS_KEY });
          qc.invalidateQueries({ queryKey: SETTINGS_KEY });
        }}
        onTestPosted={(res) => {
          setTestPostResults((prev) => ({ ...prev, [res.platform]: res }));
        }}
      />
    </Layout>
  );
}

function ConnectorBox({
  item,
  readOnly,
  onOpen,
}: {
  item: SocialIntegration;
  readOnly: boolean;
  onOpen: () => void;
}) {
  return (
    <div className="glass flex flex-col justify-between gap-4 rounded-3xl p-4 transition hover:-translate-y-0.5 hover:shadow-pop-sm">
      <div>
        <div className="flex items-center justify-between gap-2">
          <Badge tone={item.platform} />
          <span
            className={`inline-flex items-center gap-1.5 text-[11px] font-bold ${
              item.connected ? "text-lime-800 dark:text-lime" : "text-muted"
            }`}
          >
            <span className={`h-2 w-2 rounded-full ${item.connected ? "bg-emerald-500" : "bg-neutral-400"}`} />
            {item.connected ? "connected" : "not linked"}
          </span>
        </div>

        <div className="mt-3 flex items-center gap-2">
          <h2 className="font-display text-base font-bold">{item.name || item.platform}</h2>
          <span
            title={MODE[item.mode].hint}
            className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${MODE[item.mode].cls}`}
          >
            {MODE[item.mode].label}
          </span>
        </div>
        <p className="mt-0.5 truncate text-xs text-muted">
          {item.handle || item.endpoint_url || "No profile configured"}
        </p>
      </div>

      <div className="flex items-center justify-between gap-2 border-t border-line pt-3">
        <span className="truncate text-[11px] text-muted">
          {item.setup_needed || (item.has_api_key ? `key ${item.api_key_hint}` : item.endpoint_url ? "endpoint set" : "no setup needed")}
        </span>
        <Button
          type="button"
          size="sm"
          variant={item.connected ? "outline" : "lime"}
          onClick={onOpen}
        >
          {item.connected ? (
            <>
              <Settings2 className="h-3.5 w-3.5" /> {readOnly ? "details" : "manage"}
            </>
          ) : (
            <>
              <Link2 className="h-3.5 w-3.5" /> {readOnly ? "details" : "connect"}
            </>
          )}
        </Button>
      </div>
    </div>
  );
}

function ConnectorModal({
  item,
  readOnly,
  testResult,
  testPostResult,
  onClose,
  onUpdated,
  onTested,
  onTestPosted,
}: {
  item: SocialIntegration | null;
  readOnly: boolean;
  testResult?: IntegrationTestResult;
  testPostResult?: TestPostResult;
  onClose: () => void;
  onUpdated: () => void;
  onTested: (res: IntegrationTestResult) => void;
  onTestPosted: (res: TestPostResult) => void;
}) {
  const [name, setName] = useState("");
  const [handle, setHandle] = useState("");
  const [endpointUrl, setEndpointUrl] = useState("");
  const [accountId, setAccountId] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [connected, setConnected] = useState(false);
  const [testCaption, setTestCaption] = useState("");
  const [savedFlag, setSavedFlag] = useState(false);

  useEffect(() => {
    if (!item) return;
    setName(item.name);
    setHandle(item.handle);
    setEndpointUrl(item.endpoint_url);
    setAccountId(item.account_id);
    setConnected(item.connected);
    setApiKey("");
    setSavedFlag(false);
  }, [item]);

  const save = useMutation({
    mutationFn: (overrideConnected?: boolean) => {
      if (!item) throw new Error("No connector selected");
      return updateIntegration(item.platform, {
        name,
        handle,
        endpoint_url: endpointUrl,
        account_id: accountId,
        ...(apiKey.trim() ? { api_key: apiKey.trim() } : {}),
        connected: overrideConnected ?? connected,
      });
    },
    onSuccess: () => {
      setApiKey("");
      setSavedFlag(true);
      onUpdated();
    },
  });

  const test = useMutation({
    mutationFn: () => {
      if (!item) throw new Error("No connector selected");
      return testIntegration(item.platform);
    },
    onSuccess: onTested,
  });

  const testPost = useMutation({
    mutationFn: () => {
      if (!item) throw new Error("No connector selected");
      return sendTestPost(item.platform, testCaption);
    },
    onSuccess: onTestPosted,
  });

  if (!item) return null;

  const setup = SETUP[item.platform];
  const supportsAppConnect = item.platform === "instavibe";
  const openConnectFlow = () => {
    const base = (endpointUrl || (item.platform === "instavibe" ? "http://localhost:3000" : ""))
      .trim()
      .replace(/\/$/, "");
    if (!base) return;
    const callback = `${window.location.origin}/integrations`;
    const url = `${base}/connect?app_name=${encodeURIComponent("Vibe Studio")}&platform=${encodeURIComponent(item.platform)}&callback=${encodeURIComponent(callback)}`;
    const popup = window.open(url, "social_connect", "width=480,height=700");
    if (!popup) {
      window.location.assign(url);
    }
  };

  const error = save.error || test.error || testPost.error;

  return (
    <Dialog
      open={Boolean(item)}
      onClose={onClose}
      title={`${item.name || item.platform} connector`}
      icon={<Plug className="h-5 w-5" />}
      size="md"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-line bg-haze/60 p-3">
          <div className="flex items-center gap-2">
            <Badge tone={item.platform} />
            <span className={`text-xs font-bold ${connected ? "text-lime-800 dark:text-lime" : "text-muted"}`}>
              {connected ? `connected${item.handle ? ` · ${item.handle}` : ""}` : "not linked"}
            </span>
          </div>
          <Toggle
            label={`Connect ${item.platform}`}
            checked={connected}
            disabled={readOnly || save.isPending}
            onChange={(next) => {
              setConnected(next);
              save.mutate(next);
            }}
          />
        </div>

        <div className="space-y-3 text-xs">
          <p className="text-muted">
            <span className={`mr-1.5 rounded-full border px-2 py-0.5 text-[10px] font-bold ${MODE[item.mode].cls}`}>
              {MODE[item.mode].label}
            </span>
            {setup.intro}
            {setup.guide && (
              <a href={setup.guide.url} target="_blank" rel="noreferrer" className="ml-1 inline-flex items-center gap-0.5 font-semibold text-fg underline">
                {setup.guide.label} <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </p>
          {item.setup_needed && <p className="font-semibold text-tang-700">{item.setup_needed} to post for real.</p>}

          {setup.handle && (
            <SetupInput field={setup.handle} value={handle} disabled={readOnly} onChange={setHandle} />
          )}
          {setup.endpoint && (
            <SetupInput field={setup.endpoint} value={endpointUrl} disabled={readOnly} onChange={setEndpointUrl} />
          )}
          {setup.account && (
            <SetupInput field={setup.account} value={accountId} disabled={readOnly} onChange={setAccountId} />
          )}
          {setup.key && (
            <SetupInput
              field={{
                ...setup.key,
                label: item.has_api_key ? `${setup.key.label} (saved: ${item.api_key_hint})` : setup.key.label,
                placeholder: item.has_api_key ? "Enter a new one to replace the saved one" : setup.key.placeholder,
              }}
              secret
              value={apiKey}
              disabled={readOnly}
              onChange={setApiKey}
            />
          )}
        </div>

        <ErrorNote message={error ? errMsg(error) : undefined} />

        {savedFlag && !error && (
          <p className="flex items-center gap-1.5 rounded-xl border border-lime/50 bg-lime-50 px-3 py-2 text-xs font-medium text-lime-800 dark:text-lime">
            <CheckCircle2 className="h-4 w-4 shrink-0" /> Connector settings saved.
          </p>
        )}

        {testResult && (
          <p
            className={`flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium ${
              testResult.ok
                ? "border-lime/50 bg-lime-50 text-lime-800 dark:text-lime"
                : "border-bubble/50 bg-bubble-50 text-bubble"
            }`}
          >
            {testResult.ok ? <CheckCircle2 className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />}
            {testResult.message}
          </p>
        )}
        {!testResult && item.last_error && (
          <p className="text-xs font-medium text-bubble">{item.last_error}</p>
        )}

        {!readOnly && (
          <div className="space-y-3 border-t border-line pt-3">
            <div className="flex flex-wrap gap-2">
              {supportsAppConnect && (
                <Button type="button" size="sm" variant="lime" onClick={openConnectFlow}>
                  <Link2 className="h-3.5 w-3.5" /> connect profile
                </Button>
              )}
              <Button type="button" size="sm" variant="outline" loading={save.isPending} onClick={() => save.mutate(undefined)}>
                <Save className="h-3.5 w-3.5" /> save
              </Button>
              <Button type="button" size="sm" variant="ghost" loading={test.isPending} onClick={() => test.mutate()}>
                <RefreshCw className="h-3.5 w-3.5" /> test connection
              </Button>
            </div>

            {connected && (
              <div className="rounded-2xl border border-line bg-card/70 p-3 text-xs">
                <p className="mb-2 font-semibold">Send a test post to {item.handle || item.name}</p>
                <div className="flex flex-wrap gap-2">
                  <Input
                    value={testCaption}
                    onChange={(e) => setTestCaption(e.target.value)}
                    placeholder="Optional test caption (defaults to workspace greeting)"
                    aria-label={`Test post caption for ${item.platform}`}
                    className="h-8 flex-1 text-xs"
                  />
                  <Button
                    type="button"
                    size="sm"
                    variant="lime"
                    loading={testPost.isPending}
                    onClick={() => testPost.mutate()}
                  >
                    <Send className="h-3.5 w-3.5" /> send test post
                  </Button>
                </div>
                {testPostResult && (
                  <div
                    className={`mt-2 rounded-xl border px-3 py-2 font-medium ${
                      testPostResult.ok
                        ? "border-lime/50 bg-lime-50 text-lime-800 dark:text-lime"
                        : "border-bubble/50 bg-bubble-50 text-bubble"
                    }`}
                  >
                    <p className="flex items-center gap-1.5">
                      {testPostResult.ok ? <CheckCircle2 className="h-3.5 w-3.5 shrink-0" /> : <XCircle className="h-3.5 w-3.5 shrink-0" />}
                      {testPostResult.message}
                    </p>
                    {testPostResult.url && (
                      <a
                        href={testPostResult.url}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-1 inline-flex items-center gap-1 font-semibold underline"
                      >
                        View live post <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </Dialog>
  );
}

/** One labelled input of a network's setup form, with its help line. */
function SetupInput({
  field,
  value,
  onChange,
  disabled,
  secret = false,
}: {
  field: SetupField;
  value: string;
  onChange: (value: string) => void;
  disabled: boolean;
  secret?: boolean;
}) {
  return (
    <label className="block">
      <span className="mb-1 block font-semibold">{field.label}</span>
      <Input
        type={secret ? "password" : "text"}
        autoComplete={secret ? "new-password" : "off"}
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        placeholder={field.placeholder}
      />
      {field.help && <span className="mt-1 block text-muted">{field.help}</span>}
    </label>
  );
}
