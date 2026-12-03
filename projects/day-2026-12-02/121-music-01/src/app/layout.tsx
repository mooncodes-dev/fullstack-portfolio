import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "재즈 감상 공유",
  description: "좋아하는 재즈 명반과 감상을 공유하고, 앨범 이름으로 검색할 수 있다. 방문자가 앨범에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
