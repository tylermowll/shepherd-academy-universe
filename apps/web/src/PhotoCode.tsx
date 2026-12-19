import { QRCodeSVG } from "qrcode.react";

export default function PhotoCode({ url }: { url: string }) {
  return (
    <QRCodeSVG
      value={url}
      size={256}
      marginSize={4}
      level="M"
      title="Scan to photograph your work"
    />
  );
}
