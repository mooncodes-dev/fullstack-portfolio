import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "명상 호흡 기록 사이트",
  description: "명상 호흡법과 마음챙김 기록을 공유하고, 호흡법 이름으로 기록을 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
