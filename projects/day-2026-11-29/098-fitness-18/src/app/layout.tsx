import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "농구 슈팅 연습 기록 페이지",
  description: "농구 슈팅 연습과 성공률을 기록하고, 연습 사진을 파일로 업로드할 수 있다. 날짜로 기록을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
