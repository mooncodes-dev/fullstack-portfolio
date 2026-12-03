import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "스키 기록 페이지",
  description: "스키 활강 기록과 슬로프 정보를 관리하고, 방문자가 기록에 좋아요를 누를 수 있다. 스키장 이름으로 기록을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
