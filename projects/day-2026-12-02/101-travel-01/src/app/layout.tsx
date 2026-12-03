import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 섬마을 여행 일지",
  description: "섬 여행 기록과 배 시간표를 공유하고, 섬 이름으로 검색할 수 있다. 방문자가 여행기에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
