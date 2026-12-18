import Ionicons from "@expo/vector-icons/Ionicons";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";

import type { RedFlag } from "../lib/types";
import { useTheme } from "../lib/theme";

interface Props {
  flags: RedFlag[];
}

/** Shown when the backend detects emergency warning signs. Mirrors the web banner (web/app.js). */
export function EmergencyBanner({ flags }: Props) {
  const t = useTheme();
  if (!flags.length) return null;
  const selfHarm = flags.some((f) => f.id === "self_harm");
  const call = (number: string) => Linking.openURL(`tel:${number}`).catch(() => {});

  return (
    <View
      style={[styles.box, { backgroundColor: t.dangerBg, borderColor: t.dangerBorder }]}
      accessibilityRole="alert"
    >
      <View style={styles.row}>
        <Ionicons name="warning" size={20} color={t.dangerText} />
        <Text style={[styles.title, { color: t.dangerText }]}>
          {selfHarm ? "You don't have to go through this alone." : "This may be an emergency."}
        </Text>
      </View>
      <Text style={[styles.body, { color: t.dangerText }]}>
        {selfHarm
          ? "Please reach out now: call a crisis line (Tele-MANAS 14416 in India, 988 in the US, 116 123 in the UK) or your local emergency number."
          : "Don't wait for this chat to finish. Call your local emergency number (112 in India and Europe, 911 in the US) or go to the nearest emergency department."}
      </Text>
      {flags.map((f) => (
        <Text key={f.id} style={[styles.flag, { color: t.dangerText }]}>
          • {f.label}
        </Text>
      ))}
      <Pressable
        onPress={() => call(selfHarm ? "14416" : "112")}
        accessibilityRole="button"
        style={({ pressed }) => [styles.callBtn, { backgroundColor: t.dangerText, opacity: pressed ? 0.8 : 1 }]}
      >
        <Ionicons name="call" size={16} color={t.dangerBg} />
        <Text style={[styles.callText, { color: t.dangerBg }]}>{selfHarm ? "Call 14416" : "Call 112"}</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { marginHorizontal: 12, marginTop: 10, padding: 12, borderWidth: 1, borderLeftWidth: 4, borderRadius: 10, gap: 4 },
  row: { flexDirection: "row", alignItems: "center", gap: 8 },
  title: { fontSize: 15, fontWeight: "700", flex: 1 },
  body: { fontSize: 13, lineHeight: 18 },
  flag: { fontSize: 12 },
  callBtn: { flexDirection: "row", alignItems: "center", alignSelf: "flex-start", gap: 6, marginTop: 6, paddingHorizontal: 12, paddingVertical: 7, borderRadius: 8 },
  callText: { fontWeight: "700", fontSize: 14 },
});
