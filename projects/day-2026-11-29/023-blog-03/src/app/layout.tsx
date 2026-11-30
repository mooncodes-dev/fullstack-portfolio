import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 야간 사진 산책 블로그",
  description: "밤에 찍은 사진과 산책 코스를 기록하고, 방문자가 글에 댓글과 좋아요를 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
