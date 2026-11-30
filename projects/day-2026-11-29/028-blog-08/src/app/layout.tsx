import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 자전거 정비 일지 블로그",
  description: "자전거 정비와 부품 교체 과정을 기록하고, 회원가입과 로그인으로 나만의 정비 글을 관리할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
