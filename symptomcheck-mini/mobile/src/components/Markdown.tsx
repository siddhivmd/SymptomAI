import { Fragment } from "react";
import { Platform, StyleSheet, Text, View, type TextStyle } from "react-native";

import { parseMarkdown, type InlineSpan } from "../lib/text";

interface Props {
  text: string;
  color: string;
}

function Spans({ spans }: { spans: InlineSpan[] }) {
  return (
    <>
      {spans.map((s, i) => (
        <Text
          key={i}
          style={[s.bold && styles.bold, s.italic && styles.italic, s.code && styles.code]}
        >
          {s.text}
        </Text>
      ))}
    </>
  );
}

/** Renders assistant replies with basic markdown as native Text, so asterisks never show raw. */
export function Markdown({ text, color }: Props) {
  const base: TextStyle = { color, fontSize: 15, lineHeight: 21 };
  const blocks = parseMarkdown(text);
  return (
    <View style={styles.container}>
      {blocks.map((block, i) => {
        if (block.kind === "heading") {
          return (
            <Text key={i} style={[base, styles.bold]} selectable>
              <Spans spans={block.spans} />
            </Text>
          );
        }
        if (block.kind === "paragraph") {
          return (
            <Text key={i} style={base} selectable>
              {block.lines.map((line, j) => (
                <Fragment key={j}>
                  {j > 0 ? "\n" : null}
                  <Spans spans={line} />
                </Fragment>
              ))}
            </Text>
          );
        }
        return (
          <View key={i} style={styles.list}>
            {block.items.map((item, j) => (
              <View key={j} style={styles.listItem}>
                <Text style={[base, styles.marker]}>{block.ordered ? `${j + 1}.` : "•"}</Text>
                <Text style={[base, styles.flex]} selectable>
                  <Spans spans={item} />
                </Text>
              </View>
            ))}
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { gap: 6 },
  bold: { fontWeight: "700" },
  italic: { fontStyle: "italic" },
  code: { fontFamily: Platform.select({ ios: "Menlo", default: "monospace" }) },
  list: { gap: 3 },
  listItem: { flexDirection: "row", gap: 6 },
  marker: { minWidth: 16 },
  flex: { flex: 1 },
});
