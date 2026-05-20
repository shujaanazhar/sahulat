import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';

import type { RootStackParamList } from '../../App';
import { getTrace, type TraceEntry } from '../services/api';

type Props = NativeStackScreenProps<RootStackParamList, 'Trace'>;

const AGENT_COLORS: Record<string, string> = {
  intake: '#3b82f6',
  discovery: '#a78bfa',
  ranking: '#f59e0b',
  coordinator: '#34d399',
  booking: '#ec4899',
};

export default function TraceScreen({ route }: Props) {
  const { sessionId } = route.params;
  const [entries, setEntries] = useState<TraceEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const tr = await getTrace(sessionId);
        if (!cancelled) setEntries(tr.entries);
      } catch (e: unknown) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  function toggle(seq: number) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(seq)) next.delete(seq);
      else next.add(seq);
      return next;
    });
  }

  if (error) {
    return (
      <View style={styles.empty}>
        <Text style={styles.errorText}>⚠️ {error}</Text>
      </View>
    );
  }

  if (entries === null) {
    return (
      <View style={styles.empty}>
        <ActivityIndicator color="#3b82f6" />
        <Text style={styles.loadingText}>Loading trace…</Text>
      </View>
    );
  }

  if (entries.length === 0) {
    return (
      <View style={styles.empty}>
        <Text style={styles.emptyText}>No trace entries yet for this session.</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <View style={styles.summary}>
        <Text style={styles.summaryTitle}>{entries.length} agent steps</Text>
        <Text style={styles.summarySub}>
          Session {sessionId.slice(0, 8)}… · tap any step to inspect inputs and outputs
        </Text>
      </View>

      {entries.map((e, idx) => {
        const color = AGENT_COLORS[e.agent] ?? '#9aa0a6';
        const isOpen = expanded.has(e.seq);
        const isLast = idx === entries.length - 1;
        return (
          <View key={e.seq} style={styles.row}>
            <View style={styles.timelineCol}>
              <View style={[styles.dot, { backgroundColor: color }]} />
              {!isLast && <View style={styles.line} />}
            </View>

            <TouchableOpacity
              style={styles.entryCard}
              activeOpacity={0.7}
              onPress={() => toggle(e.seq)}
            >
              <View style={styles.entryHeader}>
                <Text style={[styles.agentName, { color }]}>{e.agent}</Text>
                {e.latency_ms !== null && (
                  <Text style={styles.latency}>{e.latency_ms}ms</Text>
                )}
              </View>
              <Text style={styles.summaryText}>{e.summary}</Text>
              {e.reasoning && <Text style={styles.reasoning}>{e.reasoning}</Text>}

              {isOpen && (
                <View style={styles.expanded}>
                  <Text style={styles.expLabel}>inputs</Text>
                  <Text style={styles.json}>{JSON.stringify(e.inputs, null, 2)}</Text>
                  <Text style={[styles.expLabel, { marginTop: 8 }]}>outputs</Text>
                  <Text style={styles.json}>{JSON.stringify(e.outputs, null, 2)}</Text>
                </View>
              )}

              <Text style={styles.tapHint}>
                {isOpen ? '▴ tap to collapse' : '▾ tap to expand inputs/outputs'}
              </Text>
            </TouchableOpacity>
          </View>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: '#0f1115' },
  content: { padding: 16, gap: 0 },
  empty: { flex: 1, justifyContent: 'center', alignItems: 'center', backgroundColor: '#0f1115', gap: 12 },
  emptyText: { color: '#9aa0a6' },
  loadingText: { color: '#9aa0a6' },
  errorText: { color: '#fca5a5', padding: 20, textAlign: 'center' },

  summary: { paddingVertical: 4, marginBottom: 16 },
  summaryTitle: { color: '#fff', fontSize: 16, fontWeight: '700' },
  summarySub: { color: '#9aa0a6', fontSize: 12, marginTop: 4 },

  row: { flexDirection: 'row', minHeight: 80 },
  timelineCol: { width: 28, alignItems: 'center' },
  dot: {
    width: 14,
    height: 14,
    borderRadius: 7,
    marginTop: 18,
    borderWidth: 3,
    borderColor: '#0f1115',
  },
  line: {
    width: 2,
    flex: 1,
    backgroundColor: '#1f232b',
    marginTop: 2,
    marginBottom: -2,
  },

  entryCard: {
    flex: 1,
    backgroundColor: '#1a1f29',
    borderRadius: 12,
    padding: 12,
    marginBottom: 12,
    marginLeft: 8,
  },
  entryHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  agentName: { fontSize: 12, fontWeight: '800', letterSpacing: 0.5, textTransform: 'uppercase' },
  latency: { color: '#9aa0a6', fontSize: 10, fontFamily: 'monospace' },
  summaryText: { color: '#fff', fontSize: 14, marginTop: 4 },
  reasoning: { color: '#9aa0a6', fontSize: 11, marginTop: 6, lineHeight: 16, fontStyle: 'italic' },

  expanded: {
    backgroundColor: '#0f1115',
    borderRadius: 8,
    padding: 10,
    marginTop: 10,
  },
  expLabel: { color: '#9aa0a6', fontSize: 10, letterSpacing: 0.5 },
  json: {
    color: '#cdd6e0',
    fontSize: 10,
    fontFamily: 'monospace',
    marginTop: 4,
    lineHeight: 14,
  },

  tapHint: { color: '#3b82f6', fontSize: 10, marginTop: 8, textAlign: 'right' },
});
