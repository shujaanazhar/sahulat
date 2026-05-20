import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import type { RootStackParamList } from '../../App';
import {
  BACKEND_URL,
  checkHealth,
  postDemo,
  postFindProviders,
  postIntake,
  type Intent,
} from '../services/api';

type Props = NativeStackScreenProps<RootStackParamList, 'Chat'>;

type Message =
  | { id: string; kind: 'user'; text: string }
  | { id: string; kind: 'agent'; intent: Intent; latencyMs: number; finding: boolean }
  | { id: string; kind: 'error'; text: string };

const SUGGESTED_PROMPTS = [
  'Mujhe kal subah G-13 mein AC technician chahiye',
  'Urgent! Water leak in kitchen, DHA Karachi',
  'Need math tutor for my son in Gulberg Lahore',
];

export default function ChatScreen({ navigation }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [backendUp, setBackendUp] = useState<boolean | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const listRef = useRef<FlatList<Message>>(null);

  useEffect(() => {
    checkHealth().then(setBackendUp);
  }, []);

  useEffect(() => {
    if (messages.length > 0) {
      requestAnimationFrame(() => listRef.current?.scrollToEnd({ animated: true }));
    }
  }, [messages.length]);

  async function send(userText: string) {
    const clean = userText.trim();
    if (!clean || busy) return;

    setBusy(true);
    setText('');
    const userMsg: Message = { id: `u-${Date.now()}`, kind: 'user', text: clean };
    setMessages((prev) => [...prev, userMsg]);

    if (demoMode) {
      // Demo path: one call returns the whole pipeline result; jump straight to
      // the Coordination screen so judges see the wow factor immediately.
      try {
        const res = await postDemo(clean, sessionId);
        setSessionId(res.session_id);
        navigation.navigate('Coordination', {
          result: {
            session_id: res.session_id,
            intent: res.intent,
            transcripts: res.transcripts,
            recommended_provider_id: res.recommended_provider_id,
            recommendation_reason:
              res.transcripts.find((t) => t.provider_id === res.recommended_provider_id)
                ?.provider_name + ' committed.' || 'Demo result',
            latency_ms: res.latency_ms,
          },
          intent: res.intent,
          ranked: res.ranked,
        });
      } catch (e: unknown) {
        const errMsg: Message = {
          id: `e-${Date.now()}`,
          kind: 'error',
          text: e instanceof Error ? e.message : String(e),
        };
        setMessages((prev) => [...prev, errMsg]);
      } finally {
        setBusy(false);
      }
      return;
    }

    try {
      const res = await postIntake(clean, sessionId);
      setSessionId(res.session_id);
      const agentMsg: Message = {
        id: `a-${Date.now()}`,
        kind: 'agent',
        intent: res.intent,
        latencyMs: res.latency_ms,
        finding: false,
      };
      setMessages((prev) => [...prev, agentMsg]);
    } catch (e: unknown) {
      const errMsg: Message = {
        id: `e-${Date.now()}`,
        kind: 'error',
        text: e instanceof Error ? e.message : String(e),
      };
      setMessages((prev) => [...prev, errMsg]);
    } finally {
      setBusy(false);
    }
  }

  async function findProviders(messageId: string, intent: Intent) {
    setMessages((prev) =>
      prev.map((m) => (m.id === messageId && m.kind === 'agent' ? { ...m, finding: true } : m)),
    );
    try {
      const result = await postFindProviders(intent, sessionId);
      setSessionId(result.session_id);
      navigation.navigate('Providers', { result });
    } catch (e: unknown) {
      const errMsg: Message = {
        id: `e-${Date.now()}`,
        kind: 'error',
        text: e instanceof Error ? e.message : String(e),
      };
      setMessages((prev) => [...prev, errMsg]);
    } finally {
      setMessages((prev) =>
        prev.map((m) => (m.id === messageId && m.kind === 'agent' ? { ...m, finding: false } : m)),
      );
    }
  }

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'bottom']}>
      <View style={styles.header}>
        <View style={styles.headerTop}>
          <View style={styles.flex}>
            <Text style={styles.title}>Sahulat</Text>
            <Text style={styles.subtitle}>
              Backend: {BACKEND_URL.replace(/^https?:\/\//, '')}{' '}
              <Text style={backendUp ? styles.ok : styles.bad}>
                {backendUp === null ? '…' : backendUp ? '● up' : '● down'}
              </Text>
            </Text>
          </View>
          <View style={styles.demoRow}>
            <Text style={[styles.demoLabel, demoMode && styles.demoLabelOn]}>
              Demo mode
            </Text>
            <Switch
              value={demoMode}
              onValueChange={setDemoMode}
              trackColor={{ false: '#1f232b', true: '#34d399' }}
              thumbColor={demoMode ? '#0f1115' : '#9aa0a6'}
            />
          </View>
        </View>
        {demoMode && (
          <Text style={styles.demoBanner}>
            Demo data — no LLM calls. Suggestion taps skip straight to the negotiation screen.
          </Text>
        )}
      </View>

      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <FlatList
          ref={listRef}
          data={messages}
          keyExtractor={(m) => m.id}
          contentContainerStyle={styles.listContent}
          ListEmptyComponent={
            <View style={styles.emptyWrap}>
              <Text style={styles.emptyTitle}>Try a request</Text>
              {SUGGESTED_PROMPTS.map((p) => (
                <TouchableOpacity key={p} style={styles.chip} onPress={() => send(p)}>
                  <Text style={styles.chipText}>{p}</Text>
                </TouchableOpacity>
              ))}
            </View>
          }
          renderItem={({ item }) => {
            if (item.kind === 'user') {
              return (
                <View style={[styles.bubble, styles.userBubble]}>
                  <Text style={styles.userText}>{item.text}</Text>
                </View>
              );
            }
            if (item.kind === 'error') {
              return (
                <View style={[styles.bubble, styles.errorBubble]}>
                  <Text style={styles.errorText}>⚠️ {item.text}</Text>
                </View>
              );
            }
            const i = item.intent;
            return (
              <View style={[styles.bubble, styles.agentBubble]}>
                <Text style={styles.agentLabel}>Intake Agent · {item.latencyMs}ms</Text>
                <Row label="Service" value={i.service_type} />
                <Row label="Location" value={i.location ?? '—'} />
                <Row label="Time" value={i.time_hint ?? '—'} />
                <Row label="Urgency" value={i.urgency} />
                <Row label="Budget" value={i.budget_hint_pkr ? `PKR ${i.budget_hint_pkr}` : '—'} />
                <Row label="Language" value={i.language} />
                <TouchableOpacity
                  style={[styles.findBtn, item.finding && styles.findBtnBusy]}
                  onPress={() => findProviders(item.id, i)}
                  disabled={item.finding || i.service_type === 'unknown'}
                >
                  {item.finding ? (
                    <ActivityIndicator color="#fff" />
                  ) : (
                    <Text style={styles.findBtnText}>
                      {i.service_type === 'unknown'
                        ? 'Need more info to search'
                        : 'Find providers →'}
                    </Text>
                  )}
                </TouchableOpacity>
              </View>
            );
          }}
        />

        <View style={styles.inputRow}>
          <TextInput
            style={styles.input}
            value={text}
            onChangeText={setText}
            placeholder="Type a service request…"
            placeholderTextColor="#888"
            editable={!busy}
            multiline
            onSubmitEditing={() => send(text)}
            returnKeyType="send"
          />
          <TouchableOpacity
            style={[styles.sendBtn, (busy || !text.trim()) && styles.sendBtnDisabled]}
            onPress={() => send(text)}
            disabled={busy || !text.trim()}
          >
            {busy ? <ActivityIndicator color="#fff" /> : <Text style={styles.sendText}>Send</Text>}
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.row}>
      <Text style={styles.rowLabel}>{label}</Text>
      <Text style={styles.rowValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#0f1115' },
  flex: { flex: 1 },
  header: {
    paddingHorizontal: 20,
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: '#1f232b',
  },
  headerTop: { flexDirection: 'row', alignItems: 'center' },
  title: { color: '#fff', fontSize: 22, fontWeight: '700' },
  subtitle: { color: '#9aa0a6', fontSize: 12, marginTop: 4 },
  ok: { color: '#34d399' },
  bad: { color: '#f87171' },
  demoRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  demoLabel: { color: '#9aa0a6', fontSize: 11, letterSpacing: 0.3 },
  demoLabelOn: { color: '#34d399' },
  demoBanner: {
    marginTop: 10,
    color: '#34d399',
    fontSize: 11,
    backgroundColor: '#1e3a2a',
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  listContent: { padding: 16, gap: 10 },
  emptyWrap: { alignItems: 'stretch', gap: 10, paddingTop: 24 },
  emptyTitle: { color: '#9aa0a6', fontSize: 14, textAlign: 'center', marginBottom: 6 },
  chip: {
    borderRadius: 14,
    backgroundColor: '#1a1f29',
    paddingVertical: 12,
    paddingHorizontal: 14,
  },
  chipText: { color: '#cdd6e0', fontSize: 14 },
  bubble: { padding: 12, borderRadius: 14, maxWidth: '88%' },
  userBubble: { alignSelf: 'flex-end', backgroundColor: '#3b82f6' },
  userText: { color: '#fff', fontSize: 15 },
  agentBubble: { alignSelf: 'flex-start', backgroundColor: '#1a1f29', minWidth: '70%' },
  agentLabel: { color: '#9aa0a6', fontSize: 11, marginBottom: 6 },
  errorBubble: { alignSelf: 'flex-start', backgroundColor: '#2a1216' },
  errorText: { color: '#fca5a5', fontSize: 13 },
  row: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 2 },
  rowLabel: { color: '#9aa0a6', fontSize: 13 },
  rowValue: { color: '#e5e7eb', fontSize: 13, fontWeight: '600' },
  findBtn: {
    marginTop: 10,
    backgroundColor: '#3b82f6',
    borderRadius: 10,
    paddingVertical: 10,
    alignItems: 'center',
  },
  findBtnBusy: { opacity: 0.7 },
  findBtnText: { color: '#fff', fontWeight: '700', fontSize: 13 },
  inputRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    padding: 10,
    gap: 8,
    borderTopWidth: 1,
    borderTopColor: '#1f232b',
    backgroundColor: '#0f1115',
  },
  input: {
    flex: 1,
    backgroundColor: '#1a1f29',
    color: '#fff',
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 10,
    fontSize: 15,
    maxHeight: 120,
  },
  sendBtn: {
    backgroundColor: '#3b82f6',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 12,
    minWidth: 70,
    alignItems: 'center',
  },
  sendBtnDisabled: { opacity: 0.5 },
  sendText: { color: '#fff', fontWeight: '700' },
});
