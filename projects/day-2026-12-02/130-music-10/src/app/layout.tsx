import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "포크 감상 공유",
  description: "포크 명곡과 통기타 이야기를 공유하고, 가수 이름으로 검색할 수 있다. 방문자가 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
