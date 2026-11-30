import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "어린이 줄넘기 챌린지 페이지",
  description: "어린이 줄넘기 기록과 챌린지를 정리하고, 줄넘기 사진을 파일로 업로드할 수 있다. 날짜로 기록을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
