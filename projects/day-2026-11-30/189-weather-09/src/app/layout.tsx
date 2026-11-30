import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "골프장 날씨 사이트",
  description: "골프장별 날씨와 라운딩 적정 정보를 제공하고, 골프장 이름으로 날씨 기록을 검색할 수 있다. 방문자가 날씨 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
