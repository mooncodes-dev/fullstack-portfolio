import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "세차 날씨 기록 페이지",
  description: "세차하기 좋은 날씨와 먼지 예보를 기록하고, 회원가입과 로그인으로 나만의 기록을 관리할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
