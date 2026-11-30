import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 도시 탐험 사진 블로그",
  description: "도시의 골목과 숨은 장소를 사진으로 기록하고, 장소 이름으로 글을 검색할 수 있다. 방문자가 사진에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
