import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "동요 작곡 기록 페이지",
  description: "직접 지은 동요와 가사를 공유하고, 회원가입과 로그인으로 나만의 작곡 기록을 관리할 수 있다. 방문자가 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
