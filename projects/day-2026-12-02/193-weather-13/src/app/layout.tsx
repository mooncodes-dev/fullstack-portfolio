import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "해수욕장 날씨 정보",
  description: "해수욕장별 날씨와 수온 정보를 제공하고, 해수욕장 사진을 파일로 업로드할 수 있다. 방문자가 날씨 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
