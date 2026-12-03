import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "패들보드 기록 페이지",
  description: "패들보드 라이딩과 호수 코스를 기록하고, 방문자가 기록에 좋아요를 누를 수 있다. 코스 이름으로 기록을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
