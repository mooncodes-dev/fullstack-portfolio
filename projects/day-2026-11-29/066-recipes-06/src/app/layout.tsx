import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "여름철 냉면 레시피 사이트",
  description: "여름에 먹는 냉면과 냉국수 레시피를 모으고, 회원가입과 로그인으로 나만의 냉면 레시피를 관리할 수 있다. 방문자가 레시피에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
